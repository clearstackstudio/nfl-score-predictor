"""Daily NCAAB picks: current ratings -> today's (or tomorrow's) games.

Mirrors src/nba/daily_picks.py. Trains the adjusted-efficiency model on
data/ncaab/games.csv plus every data/ncaab/merged/YYYY-MM-DD.json finals
day through yesterday, chronologically (prediction precedes update, same
leakage-safe discipline as backtest.py), then predicts the target day's
games against the latest logged consensus line and writes
site/data/ncaab_picks.json. The day's picks are appended to
site/data/ncaab_season_2027.json, which grade_day.py later grades.

Honesty rules (same as the rest of this repo):
  - The betting line is NEVER a model input, anywhere. It is only the
    benchmark the picks are compared against.
  - A game that has already tipped -- at odds-capture time or at
    generation time -- is NEVER published (commence-time guard, added
    2026-12-12 after the Dec 8-11 boards were built from an 8:39 PM PT
    capture of games that had tipped at 6:30-7:02 PM PT, i.e. in-game
    lines published as pregame picks; Bryant chose fix-only, so the
    Dec 8-11 record stands as published and this guard prevents a
    recurrence).
  - Prediction precedes update; games train in chronological order.
  - Exhibition/preseason games are excluded from training and flagged
    experimental in the output (the model was validated on
    regular/postseason games only).

November note: the model uses full-weight updates from game one
(experiment H, 2026-10-10: the old Nov/Dec downweighting anchored the
model to weak preseason priors in the transfer-portal era).

Usage:
    TZ=America/Los_Angeles .venv-cfb/bin/python src/ncaab/daily_picks.py \
        [--date YYYY-MM-DD] [--force]
"""
from __future__ import annotations

import argparse
import csv
import datetime
import json
import math
import re
import statistics
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.append(str(Path(__file__).resolve().parent.parent))
from efficiency import NCAABEfficiency, HOME_EDGE_PTS, sanitize_poss
from features import apply_rest_adjustment, apply_rest_adjustment_total
from teams import normalize_team, NON_D1_TEAMS
from logos import logo_path
from top_confidence import su_fields, tier_fields
from recalibration import recalibrate

REPO = Path(__file__).resolve().parent.parent.parent
DATA = REPO / "data" / "ncaab"
SITE_DATA = REPO / "site" / "data"
PT = ZoneInfo("America/Los_Angeles")

SEASON = 2027  # 2026-27 season, ending-year convention like games.csv

# Residual noise of OUR model on the 2013-2026 walk-forward backtest
# (data/ncaab/backtest_results.md, final model). Same role as the NBA
# pipeline's MARGIN_SD/TOTAL_SD: P(picked side covers) = Phi(|edge| / sd) --
# display probability only. The raw Phi value goes through empirical
# recalibration (src/recalibration.py) before display.
MARGIN_SD = 12.3
TOTAL_SD = 18.2

# Rest adjustment: DROPPED (0.0). The backtest tuning split showed a
# -0.16 pts/day margin slope improving RMSE by 0.006 -- inside noise with
# an implausible sign (see src/ncaab/backtest.py USE_REST). Kept at 0.0.
REST_MARGIN_PTS_PER_DAY = 0.0
REST_TOTAL_PTS_PER_DAY = 0.0
REST_MEAN_DAYS = 3.0

SPREAD_PICK_MIN = 0.5  # |spread edge| needed to publish a spread pick
TOTAL_PICK_MIN = 1.0   # |total edge| needed to publish a total pick

# Total circuit breaker (mirrors the NBA pipeline): if our total is more
# than this many points from the market total, publish no total pick.
TOTAL_CIRCUIT = 8.5

# N3 totals shrinkage, adopted 2026-12-28 (see n3_shrink_total and the
# application point in main): every published total is the raw model
# total shrunk toward the expanding league-average actual total with
# s = 0.75 -- total' = anchor + 0.75 * (total - anchor). The factor is
# Study #2's walk-forward modal choice, frozen by pre-registration;
# it is NOT re-fit per season. Spreads are not shrunk.
TOTAL_SHRINKAGE_S = 0.75

# Regular-season openers by ending-year season. A game tipping before its
# season's opener is preseason/exhibition: excluded from training, flagged
# experimental in the picks output.
SEASON_OPENERS = {2027: datetime.date(2026, 11, 1)}


def normal_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def fair_american(p: float) -> str:
    if p > 0.5:
        return f"-{round(100 * p / (1 - p))}"
    if p < 0.5:
        return f"+{round(100 * (1 - p) / p)}"
    return "+100"


def pick_spread_label(pick_side: str | None, line_margin: float,
                      home: str, away: str) -> str | None:
    if not pick_side:
        return None
    team = home if pick_side == "home" else away
    margin = line_margin if pick_side == "home" else -line_margin
    if abs(margin) < 0.05:
        return "Pick'em"
    return f"{team} -{margin:g}" if margin > 0 else f"{team} +{-margin:g}"


def pick_total_label(pick_total: str | None, line_total: float) -> str | None:
    if not pick_total:
        return None
    return f"{'Over' if pick_total == 'over' else 'Under'} {line_total:g}"


def season_of(d: datetime.date) -> int:
    """NCAAB season ending year for a calendar date (Nov-Dec -> next year)."""
    return d.year + 1 if d.month >= 11 else d.year


def is_preseason(commence: datetime.date) -> bool:
    opener = SEASON_OPENERS.get(season_of(commence))
    if opener is None:
        opener = datetime.date(season_of(commence) - 1, 11, 1)
        print(f"WARNING: no opener on record for season {season_of(commence)}; "
              f"assuming {opener} for preseason detection")
    return commence < opener


def consensus_line(game: dict) -> tuple[float, float] | None:
    """Median spread/total across bookmakers in an odds-snapshot game.

    Spread returned in home-margin convention (positive = home favored):
    The Odds API quotes each team's spread point from that team's
    perspective (negative = favored), so home margin = -(home team's point).
    Returns None when no book has both a spread and a total.
    """
    spreads, totals = [], []
    for bm in game.get("bookmakers", []):
        for m in bm.get("markets", []):
            outcomes = {o["name"]: o.get("point") for o in m.get("outcomes", [])}
            if m.get("key") == "spreads" and game["home_team"] in outcomes:
                pt = outcomes[game["home_team"]]
                if pt is not None:
                    spreads.append(-float(pt))
            elif m.get("key") == "totals" and "Over" in outcomes:
                pt = outcomes["Over"]
                if pt is not None:
                    totals.append(float(pt))
    if not spreads or not totals:
        return None
    return statistics.median(spreads), statistics.median(totals)


def consensus_moneyline(game: dict) -> dict[str, float]:
    """Median moneyline (h2h) price per team across bookmakers in an
    odds-snapshot game, keyed by the snapshot's raw team names. Empty
    when no book lists an h2h market for the game."""
    prices: dict[str, list[float]] = {}
    for bm in game.get("bookmakers", []):
        for m in bm.get("markets", []):
            if m.get("key") != "h2h":
                continue
            for o in m.get("outcomes", []):
                if o.get("price") is not None:
                    prices.setdefault(o["name"], []).append(float(o["price"]))
    return {t: statistics.median(v) for t, v in prices.items() if v}


def american_from_decimal(dec: float) -> str:
    """American odds string for a decimal-odds multiplier."""
    profit = dec - 1.0
    if profit >= 1.0:
        return f"+{round(profit * 100)}"
    if profit > 0:
        return f"-{round(100 / profit)}"
    return "+100"


def canonical_teams(season: int) -> set[str]:
    """CBBD team names for a season (the D1 membership list). Falls back to
    the most recent season on disk."""
    for s in (season, season - 1, 2026):
        p = DATA / "raw" / f"d1_{s}.json"
        if p.exists():
            return set(json.loads(p.read_text()))
    raise FileNotFoundError("no d1_<season>.json found under data/ncaab/raw/")


def load_training_rows(yesterday: datetime.date) -> pd.DataFrame:
    """games.csv + every merged finals day through yesterday, chronological.

    Preseason/exhibition finals are excluded. Team names are already
    canonical CBBD names in games.csv; merged finals are normalized
    (fail loud on unknown names, except NON_D1_TEAMS finals, which are
    skipped loudly -- a non-D1 opponent has no CBBD rating).
    """
    rows = []
    hist = pd.read_csv(DATA / "games.csv", parse_dates=["date"])
    for r in hist.itertuples():
        rows.append({
            "date": r.date.date() if hasattr(r.date, "date") else r.date,
            "season": int(r.season),
            "home_team": r.home_team, "away_team": r.away_team,
            "home_score": float(r.home_score), "away_score": float(r.away_score),
            "neutral": bool(int(r.neutral)),
            "poss": float(r.poss) if pd.notna(r.poss) else None,
        })
    season = SEASON
    canon = canonical_teams(season)
    merged_dir = DATA / "merged"
    if merged_dir.is_dir():
        for p in sorted(merged_dir.glob("*.json")):
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", p.name):
                continue
            day = json.loads(p.read_text())
            if day.get("date", "") > yesterday.isoformat():
                continue
            for g in day.get("games", []):
                final = g.get("final")
                if not final:
                    continue
                commence = datetime.datetime.fromisoformat(
                    g["commence_time"]).date()
                if is_preseason(commence):
                    continue
                if (g["home_team"] in NON_D1_TEAMS
                        or g["away_team"] in NON_D1_TEAMS):
                    # D1-vs-non-D1 final: the non-D1 school has no CBBD
                    # rating, so the game cannot enter training. Skip it
                    # loudly; any other unmappable name still raises in
                    # normalize_team below.
                    print(f"  WARNING: skipping non-D1 final "
                          f"{g['away_team']} @ {g['home_team']} "
                          f"({p.name}) -- not in training")
                    continue
                rows.append({
                    "date": commence,
                    "season": season_of(commence),
                    "home_team": normalize_team(g["home_team"], canon),
                    "away_team": normalize_team(g["away_team"], canon),
                    "home_score": float(final["home_score"]),
                    "away_score": float(final["away_score"]),
                    "neutral": bool(g.get("neutral_site", False)),
                    "poss": None,
                })
    df = pd.DataFrame(rows).sort_values("date").reset_index(drop=True)
    return df


def compute_lg_total_prior(cutoff: datetime.date) -> tuple[float, int, int, int]:
    """(anchor, n_hist, n_merged, n_total) -- the N3 shrinkage anchor:
    the expanding mean of actual totals over the training corpus
    through the cutoff. Mirrors shadow_n3.compute_lg_total_prior
    EXACTLY (the corpus the Study #2 pre-registration specifies):
    games.csv rows with a recorded spread AND total dated on or
    before the cutoff, plus merged finals dated on or before the
    cutoff with preseason/exhibition finals excluded. Keep the two
    implementations in sync -- the Dec 27, 2026 final settle that
    Bryant adopted N3 on was graded against this definition."""
    tot_sum, n_hist = 0.0, 0
    with open(DATA / "games.csv", newline="") as f:
        for r in csv.DictReader(f):
            if not r["spread"] or not r["total"]:
                continue  # the frame's lined-games filter
            if r["date"] > cutoff.isoformat():
                continue
            tot_sum += float(r["home_score"]) + float(r["away_score"])
            n_hist += 1
    n_merged = 0
    merged_dir = DATA / "merged"
    if merged_dir.is_dir():
        for p in sorted(merged_dir.glob("*.json")):
            stem = p.stem
            if len(stem) != 10 or stem > cutoff.isoformat():
                continue
            day = json.loads(p.read_text())
            for g in day.get("games", []):
                fin = g.get("final")
                if not fin:
                    continue
                commence = datetime.datetime.fromisoformat(
                    g["commence_time"]).date()
                if is_preseason(commence):
                    continue
                tot_sum += (float(fin["home_score"])
                            + float(fin["away_score"]))
                n_merged += 1
    n = n_hist + n_merged
    return (round(tot_sum / n, 4) if n else float("nan"),
            n_hist, n_merged, n)


def n3_shrink_total(our_total: float, lg_prior: float) -> float:
    """The N3 transform (identical to shadow_n3.n3_arm's total):
    shrink a total toward the league anchor. The input is the
    published-basis total -- the raw model total already rounded to
    0.1, the same basis the shadow arm was defined and graded on."""
    return round(lg_prior + TOTAL_SHRINKAGE_S * (our_total - lg_prior), 1)


def train(df: pd.DataFrame, roll_to_season: int | None = None
          ) -> tuple[NCAABEfficiency, dict]:
    """Chronological training; returns (model, last game date per team).

    Season boundaries call new_season() once per season step.
    """
    model = NCAABEfficiency()
    last_season = None
    last_date: dict[tuple[str, int], datetime.date] = {}
    for r in df.itertuples():
        season = int(r.season)
        if last_season is not None and season != last_season:
            for _ in range(season - last_season):
                model.new_season()
        last_season = season
        _ = model.predict(r.home_team, r.away_team, neutral=r.neutral)
        # Merged finals don't carry pace: use the model's own tempo
        # estimate so the PPP update stays consistent. Box pace is
        # sanitized (see efficiency.sanitize_poss).
        poss = sanitize_poss(r.poss, int(r.season))
        if poss is None:
            poss = model.predict_poss(r.home_team, r.away_team)
        d = r.date
        model.update(r.home_team, r.away_team, r.home_score, r.away_score,
                     poss)
        for team in (r.home_team, r.away_team):
            key = (team, season)
            if key not in last_date or d > last_date[key]:
                last_date[key] = d
    if roll_to_season is not None and last_season is not None:
        for _ in range(last_season + 1, roll_to_season + 1):
            model.new_season()
    return model, last_date


def export_power_rankings(model: NCAABEfficiency, season: int,
                          canon: set[str],
                          note: str | None = None) -> None:
    """Write site/data/ncaab_power_rankings.json from the trained model.

    Read-only use of the ratings, in the model's native units:
    rating = (off - def) * 100 = net efficiency, i.e. expected points
    scored minus points allowed per 100 possessions against a
    league-average opponent on a neutral court (exactly what
    NCAABEfficiency.predict computes per possession against a
    league-average team). Only teams in the current D1 membership list
    that the model actually rates are listed. Movement arrows come from
    the previous export when its date differs; same-day re-runs keep the
    morning's baseline (the daily analog of the NFL export's week rule).
    """
    dest = SITE_DATA / "ncaab_power_rankings.json"
    today = datetime.datetime.now(PT).strftime("%Y-%m-%d")
    prev_ranks: dict[str, int] = {}
    try:
        old = json.loads(dest.read_text())
        if old.get("asof") is not None and old.get("asof") != today:
            for t in old.get("teams", []):
                if t.get("abbr") and t.get("rank"):
                    prev_ranks[t["abbr"]] = int(t["rank"])
        elif old.get("asof") is not None:
            for t in old.get("teams", []):
                if t.get("abbr") and t.get("prev_rank"):
                    prev_ranks[t["abbr"]] = int(t["prev_rank"])
    except Exception:
        pass
    rows = sorted(
        ((round((model.off[t] - model.deff[t]) * 100.0, 1), t)
         for t in canon if t in model.off and t in model.deff),
        key=lambda r: (-r[0], r[1]))
    teams = [
        {"rank": i + 1, "team": t, "abbr": t, "rating": pts,
         "prev_rank": prev_ranks.get(t)}
        for i, (pts, t) in enumerate(rows)
    ]
    out = {
        "sport": "ncaab",
        "season": int(season),
        "asof": today,
        "updated": datetime.datetime.now(PT).strftime("%Y-%m-%d %H:%M %Z"),
        "note": note or ("Model-internal predictive ratings: net efficiency "
                 "-- expected points scored minus points allowed per 100 "
                 "possessions vs a league-average opponent, from the "
                 "model's per-possession efficiency ratings. Not a resume "
                 "ranking; moves only on game results."),
        "teams": teams,
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=2))
    print(f"NCAAB power rankings: {len(teams)} teams -> {dest}")


def rest_days(team: str, season: int, game_date: datetime.date,
              last_date: dict) -> float:
    prev = last_date.get((team, season))
    if prev is None:
        return float("nan")
    return float(min(max((game_date - prev).days - 1, -1), 10))


def latest_snapshot() -> tuple[str, dict] | None:
    """Freshest odds data: merged/<date>.json preferred (superset of the raw
    odds log), else the raw odds_log/<date>.json. Returns (date, data).

    The odds logger's later captures for a date land in timestamped files
    (<date>_HHMMSS.json) instead of overwriting the plain one, so within a
    date the newest timestamped capture is the freshest data and wins over
    the plain file (mirrors src/nba/daily_picks.py, where the plain-only
    read missed Dallas @ Golden State, posted between the two evening
    captures on 2026-12-21)."""
    cands: dict[str, tuple[str, bool, Path]] = {}
    for dname in ("merged", "odds_log"):
        d = DATA / dname
        if not d.is_dir():
            continue
        for p in d.glob("*.json"):
            m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})(?:_(\d{6}))?\.json",
                             p.name)
            if not m:
                continue
            date, ts = m.group(1), m.group(2) or ""
            # Freshest capture wins; merged/ breaks ties (same games plus
            # any merged finals).
            cand = (ts, dname == "merged", p)
            if date not in cands or cand[:2] >= cands[date][:2]:
                cands[date] = cand
    if not cands:
        return None
    latest = max(cands)
    return latest, json.loads(cands[latest][2].read_text())


def pt_date(iso: str) -> datetime.date:
    return datetime.datetime.fromisoformat(iso).astimezone(PT).date()


def build_parlay(picks: list[dict],
                 ml_prices: dict[str, dict] | None = None) -> dict | None:
    """Parlay of the day: Top-Confidence moneyline legs (changed
    2026-12-20, Bryant-approved).

    The old build parlayed the day's three highest cover/ou
    probabilities -- which sit at 0.51-0.53, so the parlay was a ~13%
    ticket (it went 2-39). The parlay is now built from the frozen
    Top-Confidence tier instead: the model's straight-up favorite in
    games where that favorite's win probability is >= 0.90 (the same
    top_confidence flag frozen onto each pick at generation). Up to 3
    legs, highest win probability first; fewer than 2 tier games means
    no parlay that day.

    book_pays is computed from the day's actual market moneyline
    prices (median across books, combined as a parlay) and is included
    only when every leg has one -- never invented.
    """
    legs = []
    for p in picks:
        if not p.get("top_confidence"):
            continue
        fav_home = p["our_spread"] > 0
        fav = p["home"] if fav_home else p["away"]
        fav_prob = p["win_prob"] if fav_home else round(1.0 - p["win_prob"], 3)
        legs.append({"game": f"{p['away']} @ {p['home']}",
                     "market": "moneyline",
                     "label": f"{fav} ML",
                     "prob": fav_prob,
                     "team": fav})
    legs.sort(key=lambda l: -l["prob"])
    legs = legs[:3]
    if len(legs) < 2:
        return None
    combined = round(math.prod(l["prob"] for l in legs), 3)
    out = {"legs": legs, "combined_prob": combined,
           "fair_odds": fair_american(combined)}
    if ml_prices:
        dec = 1.0
        for l in legs:
            price = (ml_prices.get(l["game"]) or {}).get(l["team"])
            if price is None:
                dec = None
                break
            dec *= (1.0 + price / 100.0) if price > 0 \
                else (1.0 + 100.0 / abs(price))
        if dec is not None:
            out["book_pays"] = american_from_decimal(dec)
    return out


def validate_picks(picks: list[dict]) -> None:
    for p in picks:
        se = abs(p["spread_edge"])
        if p["pick_spread"]:
            assert 0.5 <= p["cover_prob"] <= 1.0, p
            assert se >= SPREAD_PICK_MIN - 0.05, p
        else:
            assert p["cover_prob"] is None and se < SPREAD_PICK_MIN + 0.05, p
        if p["pick_total"]:
            assert 0.5 <= p["ou_prob"] <= 1.0, p
        else:
            assert p["ou_prob"] is None, p
        if "win_prob" in p:
            fav = max(p["win_prob"], 1.0 - p["win_prob"])
            assert 0.0 < p["win_prob"] < 1.0, p
            # Stored win_prob is rounded to 3 dp; the flag was computed
            # unrounded, so allow rounding slack at the 0.90 boundary.
            if p["top_confidence"]:
                assert fav >= 0.895, p
            else:
                assert fav <= 0.905, p
        # Straight-up pick (2027-01-01): checked only when present --
        # boards published before the fields existed must still validate.
        if p.get("su_pick") is not None:
            assert p["su_pick"] == ("home" if p["our_spread"] >= 0 else "away"), p
            assert abs(p["su_prob"] - max(p["win_prob"], 1.0 - p["win_prob"])) < 0.0011, p


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate today's NCAAB picks")
    ap.add_argument("--date", default=None,
                    help="game day YYYY-MM-DD (default: today, PT)")
    ap.add_argument("--force", action="store_true",
                    help="overwrite a day entry that was already graded")
    args = ap.parse_args()

    today = datetime.datetime.now(PT).date()
    target = (datetime.date.fromisoformat(args.date) if args.date else today)
    yesterday = today - datetime.timedelta(days=1)

    snap = latest_snapshot()
    if snap is None:
        print("no odds snapshots found; cannot generate picks")
        sys.exit(1)
    snap_date, odds = snap

    # Commence-time guard (2026-12-12): a game is publishable only if it
    # tips AFTER both the odds capture and this generation run. The
    # cutoff is the later of the two, so a line captured pre-tip still
    # cannot be published post-tip.
    now_pt = datetime.datetime.now(PT)
    cutoff = now_pt
    cap_raw = odds.get("captured_at_utc") or odds.get("odds_captured_at_utc")
    if cap_raw:
        cap = datetime.datetime.fromisoformat(cap_raw)
        if cap.tzinfo is None:
            cap = cap.replace(tzinfo=datetime.timezone.utc)
        if cap > cutoff:
            cutoff = cap
    cutoff_pt = cutoff.astimezone(PT)
    cand_days = (target, target + datetime.timedelta(days=1))
    unstarted_by_day: dict[datetime.date, list[dict]] = {}
    started_skips = 0
    for g in odds.get("games", []):
        if not g.get("commence_time"):
            continue
        ct = datetime.datetime.fromisoformat(g["commence_time"])
        if ct <= cutoff:
            if pt_date(g["commence_time"]) in cand_days:
                started_skips += 1
                print(f"  GUARD: skip {g['away_team']} @ {g['home_team']} "
                      f"-- tipped {ct.astimezone(PT):%Y-%m-%d %H:%M %Z}, "
                      f"not after the {cutoff_pt:%Y-%m-%d %H:%M %Z} cutoff")
            continue
        unstarted_by_day.setdefault(pt_date(g["commence_time"]),
                                    []).append(g)
    if started_skips:
        print(f"GUARD: excluded {started_skips} already-started game(s) "
              f"from snapshot {snap_date}")

    game_date = None
    day_games: list[dict] = []
    for cand in cand_days:
        if unstarted_by_day.get(cand):
            game_date, day_games = cand, unstarted_by_day[cand]
            break
    if game_date is not None:
        # Fail loud rather than publish a started game if the filter
        # above is ever bypassed or edited away.
        assert all(datetime.datetime.fromisoformat(g["commence_time"]) > cutoff
                   for g in day_games), "board contains a started game"
    if game_date is None:
        # Rankings still refresh on no-game days: they are the model's
        # current state (e.g. preseason ratings carried across the
        # offseason rollover), independent of any slate.
        df = load_training_rows(yesterday)
        model, _last_date = train(df, roll_to_season=SEASON)
        export_power_rankings(model, SEASON, canonical_teams(SEASON))
        out = {
            "sport": "ncaab", "season": SEASON, "date": target.isoformat(),
            "preseason": False, "experimental_note": None,
            "generated": datetime.datetime.now(PT).strftime("%Y-%m-%d %H:%M %Z"),
            "disclaimer": ("Model probabilities for entertainment. Our backtest "
                           "shows no proven edge vs the closing line — track "
                           "record published openly."),
            "parlay": None, "picks": [],
            "pending_reason": (
                f"No NCAAB games with logged lines on {target} or "
                f"{target + datetime.timedelta(days=1)}. "
                f"(Regular season starts Nov 1, 2026.)"),
            "odds_snapshot": snap_date,
        }
        dest = SITE_DATA / "ncaab_picks.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(out, indent=2))
        print(f"no games {target} or +1d -> {dest} (pending)")
        return

    print(f"game day {game_date} ({len(day_games)} games in snapshot {snap_date})")

    df = load_training_rows(yesterday)
    print(f"training: {len(df):,} games through {df['date'].max()}")
    season = season_of(game_date)
    model, last_date = train(df, roll_to_season=season)

    preseason_day = is_preseason(game_date)
    experimental_note = None
    if preseason_day:
        experimental_note = (
            "Preseason/exhibition games -- rotations and effort differ from "
            "the regular season, and this model was validated on "
            "regular/postseason games only. Treat these picks as experimental.")

    canon = canonical_teams(season)
    export_power_rankings(model, season, canon)

    # N3 anchor for this run: the expanding league-average actual
    # total over the training corpus through yesterday -- the same
    # "through yesterday" boundary load_training_rows trains on, and
    # the cutoff the shadow's frozen per-day anchors used.
    lg_prior, _n_hist, _n_merged, n_anchor = compute_lg_total_prior(
        yesterday)
    if not math.isfinite(lg_prior):
        print("WARNING: N3 anchor unavailable (empty training corpus); "
              "totals will be published unshrunk")
    print(f"N3 totals anchor: {lg_prior} (mean actual total over "
          f"{n_anchor:,} corpus games through {yesterday})")

    seen = set()
    picks = []
    ml_prices: dict[str, dict] = {}
    skipped_unmappable: list[str] = []
    for g in sorted(day_games, key=lambda x: x["commence_time"]):
        try:
            home = normalize_team(g["home_team"], canon)
            away = normalize_team(g["away_team"], canon)
        except ValueError as e:
            # One bad Odds API name must never kill the whole slate:
            # skip the game loudly (cf. the merge swap-fix hardening).
            # Training rows still fail loud -- this tolerance applies
            # only to the nightly odds snapshot.
            skipped_unmappable.append(
                f"{g['away_team']} @ {g['home_team']}")
            print(f"  WARNING: skipping game with unmappable team "
                  f"name: {e}")
            continue
        if (home, away) in seen:
            continue
        seen.add((home, away))
        line = consensus_line(g)
        if line is None:
            print(f"  skip {away} @ {home}: no book with spread+total")
            continue
        line_margin, line_total = line
        neutral = bool(g.get("neutral_site", False))

        saved_edge = model.home_edge
        if neutral:
            model.home_edge = 0.0
        our_margin, our_total = model.predict(home, away, neutral=neutral)
        model.home_edge = saved_edge

        hr = rest_days(home, season, game_date, last_date)
        ar = rest_days(away, season, game_date, last_date)
        our_margin = apply_rest_adjustment(our_margin, hr, ar,
                                           pts_per_day=REST_MARGIN_PTS_PER_DAY)
        our_total = apply_rest_adjustment_total(our_total, hr, ar,
                                                pts_per_day=REST_TOTAL_PTS_PER_DAY,
                                                mean_days=REST_MEAN_DAYS)

        spread_edge = our_margin - line_margin
        # N3 totals shrinkage s=0.75, adopted 2026-12-28 on the Dec 27
        # final settle (RMSE 17.48 vs 17.58; +1.63 O/U winners/week).
        # The raw model total, rounded to 0.1 (the published basis the
        # shadow arm was defined on), is shrunk 25% toward the league
        # anchor, and the pick rules and ou_prob below see the shrunk
        # total's edge rounded to 0.1 -- exactly as shadow_n3.n3_arm
        # computed it. Spreads, win_prob and the parlay are untouched.
        if math.isfinite(lg_prior):
            our_total = n3_shrink_total(round(our_total, 1), lg_prior)
            total_edge = round(our_total - line_total, 1)
        else:
            total_edge = our_total - line_total

        pick_side = ("home" if spread_edge > 0 else "away") \
            if abs(spread_edge) >= SPREAD_PICK_MIN else None
        pick_total = ("over" if total_edge > 0 else "under") \
            if abs(total_edge) >= TOTAL_PICK_MIN else None
        total_note = None
        if pick_total and abs(total_edge) > TOTAL_CIRCUIT:
            pick_total = None
            total_note = ("No play -- our total is too far from the market "
                          "to trust.")
        cover_prob = recalibrate(normal_cdf(abs(spread_edge) / MARGIN_SD),
                                 "ncaab", "ats")
        ou_prob = recalibrate(normal_cdf(abs(total_edge) / TOTAL_SD),
                              "ncaab", "totals")

        ct = datetime.datetime.fromisoformat(g["commence_time"]).astimezone(PT)
        # Top-confidence tier (frozen at generation, never recomputed):
        # win_prob = Phi(our_spread / 13.76), tier at favorite >= 90%.
        tc = tier_fields(round(our_margin, 1))
        picks.append({
            "away": away, "home": home,
            "away_abbr": away, "home_abbr": home,
            # Presentation only: locally hosted logo path (null when the
            # team's logo has not been fetched -- see logos.py).
            "away_logo": logo_path(away), "home_logo": logo_path(home),
            "gameday": ct.strftime("%Y-%m-%d"),
            "weekday": ct.strftime("%A"),
            "neutral": neutral,
            "preseason": preseason_day,
            "line_spread": round(line_margin, 1),
            "line_total": line_total,
            "our_spread": round(our_margin, 1),
            "our_total": round(our_total, 1),
            "spread_edge": round(spread_edge, 1),
            "total_edge": round(total_edge, 1),
            "pick_spread": pick_side,
            "pick_total": pick_total,
            "pick_spread_label": pick_spread_label(pick_side, line_margin, home, away),
            "pick_total_label": pick_total_label(pick_total, line_total),
            "pick_total_note": total_note,
            "spread_labels": {
                "home": pick_spread_label("home", line_margin, home, away),
                "away": pick_spread_label("away", line_margin, home, away),
            },
            "cover_prob": round(cover_prob, 3) if pick_side else None,
            "ou_prob": round(ou_prob, 3) if pick_total else None,
            "win_prob": tc["win_prob"],
            "top_confidence": tc["top_confidence"],
            # Straight-up pick for every game (2027-01-01): the model
            # favorite + its win probability, from the same win_prob.
            **su_fields(round(our_margin, 1)),
        })
        # Market moneyline prices for the parlay's book_pays, keyed by
        # canonical team name; empty when no book lists an h2h market.
        ml = consensus_moneyline(g)
        ml_prices[f"{away} @ {home}"] = (
            {home: ml[g["home_team"]], away: ml[g["away_team"]]}
            if g["home_team"] in ml and g["away_team"] in ml else {})

    parlay = build_parlay(picks, ml_prices)
    validate_picks(picks)

    out = {
        "sport": "ncaab", "season": season, "date": game_date.isoformat(),
        "preseason": preseason_day,
        "experimental_note": experimental_note,
        "generated": datetime.datetime.now(PT).strftime("%Y-%m-%d %H:%M %Z"),
        "disclaimer": ("Model probabilities for entertainment. Our backtest "
                       "shows no proven edge vs the closing line — track "
                       "record published openly."),
        "parlay": parlay,
        "picks": picks,
        "odds_snapshot": snap_date,
    }
    dest = SITE_DATA / "ncaab_picks.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=2))
    print(f"{len(picks)} games -> {dest}")
    if skipped_unmappable:
        print(f"WARNING: {len(skipped_unmappable)} game(s) skipped -- "
              f"unmappable Odds API team name(s): "
              f"{'; '.join(skipped_unmappable)}. Add verified aliases "
              f"to KNOWN_OVERRIDES in src/ncaab/teams.py.")

    log_path = SITE_DATA / f"ncaab_season_{season}.json"
    log = json.loads(log_path.read_text()) if log_path.exists() \
        else {"sport": "ncaab", "season": season, "days": {}}
    day_key = game_date.isoformat()
    existing = log["days"].get(day_key)
    if existing and existing.get("graded") and not args.force:
        print(f"day {day_key} already graded; season log left untouched "
              f"(use --force to overwrite)")
    else:
        log["days"][day_key] = {
            "date": day_key, "generated": out["generated"],
            "preseason": preseason_day,
            "experimental_note": experimental_note,
            "graded": False, "complete": False,
            "picks": picks, "parlay": parlay,
        }
        log_path.write_text(json.dumps(log, indent=2))
        print(f"day {day_key} logged -> {log_path}")

    if parlay:
        print("Parlay of the day:")
        for l in parlay["legs"]:
            print(f"  {l['label']} ({l['game']}) {l['prob']:.0%}")
        print(f"  combined {parlay['combined_prob']:.1%} · "
              f"fair {parlay['fair_odds']} · "
              f"book pays {parlay.get('book_pays', 'n/a (no ML prices)')}")
    for p in picks:
        s = (f"{p['away']} @ {p['home']}: line {p['line_spread']:+} / "
             f"{p['line_total']}, ours {p['our_spread']:+} / {p['our_total']:.0f}")
        if p["pick_spread"]:
            s += f"  PICK {p['pick_spread']} {p['cover_prob']:.0%}"
        if p["pick_total"]:
            s += f"  {p['pick_total'].upper()} {p['ou_prob']:.0%}"
        if p.get("preseason"):
            s += "  [PRESEASON - experimental]"
        print(s)


if __name__ == "__main__":
    main()
