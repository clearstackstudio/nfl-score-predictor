"""Weekly picks generator: current team ratings -> this week's games.

Reads nflverse play-by-play (all completed games), builds opponent-adjusted
EPA ratings exactly like the backtest, then predicts the upcoming week's
games: our spread, our total, edge vs the market line, and cover
probabilities. Output: site/data/picks.json for the website.

The market line comes from the nflverse schedule (spread_line/total_line).
Our numbers never use the line as an input.

Freeze rule (2026-12-13): on a re-run, a game that has already kicked
off -- final or in progress -- keeps its previously published card
byte-for-byte. A refresh may never recompute a started game's line,
pick, or probabilities: the public record must show the pick exactly as
published. (Week 14 instance: the Friday refresh rewrote Thursday's
MIN @ NE card from the published NE +5.5 / our total 36.5 to NE +4.5 /
36.4 with the grade already attached. Bryant chose guards-forward, so
that card stays as it now shows; this freeze prevents a recurrence.)
"""
from __future__ import annotations

import datetime
import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from epa_ratings import (
    ABBR_TO_FULL, HOME_EDGE_PTS, PLAYS_PER_GAME, REPO, adjusted_ratings,
    load_qb_plays, load_team_games, qb_adjustments,
)
from weather import (fetch_kickoff_winds, indoor_total_adjustment,
                     wind_total_adjustment)
from recalibration import recalibrate, CALIBRATION_VERSION

DATA = REPO / "data"
SEASON = 2026


def normal_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def kickoff_passed(gameday: str, gametime) -> bool:
    """True once the game's scheduled kickoff is not in the future.

    nflverse gametime is Eastern ("13:00" = 1 PM ET), the same
    convention the wind fetcher uses. A missing/unparseable time
    returns False (regenerate) rather than freezing on a guess.
    """
    if gametime is None or (isinstance(gametime, float)
                             and math.isnan(gametime)):
        gametime = "13:00"
    hhmm = str(gametime)[:5]
    try:
        ko = datetime.datetime.fromisoformat(
            f"{gameday}T{hhmm}").replace(tzinfo=ZoneInfo("America/New_York"))
    except ValueError:
        return False
    return ko <= datetime.datetime.now(datetime.timezone.utc)


MARGIN_SD = 14.5  # backtest RMSE of (actual margin - our margin), 2021-2024
TOTAL_SD = 15.4   # backtest RMSE of (actual total - our total), 2021-2024
TOTAL_CIRCUIT = 7.0  # |total_edge| beyond this is more likely model error than
                     # edge (Thursday's 11.1pt miss); skip the pick instead of
                     # publishing false confidence.


def pick_spread_label(pick_side: str | None, line_margin: float,
                      home_abbr: str, away_abbr: str) -> str | None:
    """Display label from the PICKED team's perspective.

    The bug this prevents: pairing the favorite-centric number with the
    underdog's abbreviation ("NE -6.5" when the line is Bills -6.5).
    Correct output names the picked team with their own number ("NE +6.5").
    """
    if not pick_side:
        return None
    team = home_abbr if pick_side == "home" else away_abbr
    margin = line_margin if pick_side == "home" else -line_margin
    if abs(margin) < 0.05:
        return "Pick'em"
    return f"{team} -{margin:g}" if margin > 0 else f"{team} +{-margin:g}"


def pick_total_label(pick_total: str | None, line_total: float) -> str | None:
    if not pick_total:
        return None
    return f"{'Over' if pick_total == 'over' else 'Under'} {line_total:g}"


def fair_american(p: float) -> str:
    """American odds for a true probability p."""
    if p > 0.5:
        return f"-{round(100 * p / (1 - p))}"
    if p < 0.5:
        return f"+{round(100 * (1 - p) / p)}"
    return "+100"


# What US books typically pay on a standard parlay (varies by book).
BOOK_PARLAY_PAYS = {2: "+260", 3: "+600"}

# Parlay quality gate (2026-12-20, Bryant-approved): a spread/total leg
# qualifies for the parlay only at this cover probability or better.
# Below it the old build strung three ~51-53% legs into a ~13% ticket
# (the published parlay went 2-8). Fewer than 2 qualifying legs means
# no parlay that week. The Oct 19 consistency rule is unchanged: the
# parlay is still rebuilt from current picks before any leg kicks off
# and freezes once a leg has kicked off.
PARLAY_MIN_PROB = 0.55


def _norm_qb_name(nm: str) -> str:
    nm = nm.lower().replace(".", "")
    for suf in (" jr", " sr", " ii", " iii", " iv", " v"):
        if nm.endswith(suf):
            nm = nm[: -len(suf)]
    return nm.strip()


def load_qb_overrides(season: int, week: int) -> dict:
    """Manual starter overrides for mid-week QB news.

    data/qb_overrides.json: {"season": 2026, "week": 5,
                             "starters": {"PIT": "Aaron Rodgers"}}.
    Returns {team_abbr: (qb_gsis_id, display_name)}. Empty when the file is
    absent or stale.
    """
    p = DATA / "qb_overrides.json"
    if not p.exists():
        return {}
    cfg = json.loads(p.read_text())
    if cfg.get("season") != season or cfg.get("week") != week:
        print(f"qb_overrides: stale (for {cfg.get('season')} W{cfg.get('week')}), ignoring")
        return {}
    sched = pd.read_parquet(
        DATA / "schedules_games.parquet",
        columns=["home_qb_name", "home_qb_id", "away_qb_name", "away_qb_id"])
    name_to_id: dict[str, str] = {}
    for r in sched.itertuples():
        for nm, i in ((r.home_qb_name, r.home_qb_id),
                      (r.away_qb_name, r.away_qb_id)):
            if nm and i == i:
                name_to_id[_norm_qb_name(nm)] = str(i)
    def _pbp_id_for(team: str, name: str):
        """Fallback for a QB who has thrown passes but has never been a
        listed schedule starter (emergency / third-string starters — e.g.
        Joe Fagnano, BAL, 2026-11-03: no schedule row carries his name, so
        the schedule map above can never resolve him). Play-by-play passer
        names are abbreviated ('J.Fagnano'); match on first initial +
        surname among that team's passers this season, and only accept a
        unique match."""
        parts = _norm_qb_name(name).split()
        if len(parts) < 2:
            return None
        initial, surname = parts[0][0], parts[-1]
        f = DATA / f"play_by_play_{season}.parquet"
        if not f.exists():
            return None
        pbp = pd.read_parquet(f, columns=["posteam", "passer", "passer_id"])
        pbp = pbp[(pbp["posteam"] == team) & pbp["passer_id"].notna()]
        ids = set()
        for nm, i in zip(pbp["passer"], pbp["passer_id"]):
            if not nm or "." not in str(nm):
                continue
            ini, sur = str(nm).split(".", 1)
            if ini.strip().lower() == initial and \
                    _norm_qb_name(sur.strip()) == surname:
                ids.add(str(i))
        return ids.pop() if len(ids) == 1 else None

    out = {}
    for team, name in cfg.get("starters", {}).items():
        qid = name_to_id.get(_norm_qb_name(name)) or _pbp_id_for(team, name)
        if qid:
            out[team] = (qid, name)
        else:
            # No GSIS id anywhere: a starter who has never thrown an NFL
            # pass (e.g. a rookie making his first start — Carson Beck,
            # ARI, and Kyle McCord, MIA, 2026-11-10). Dropping the
            # override here would leave the site displaying the old
            # starter, so keep it as a name-only override with a sentinel
            # id: it matches no passer, so _qb_adj_for_team finds zero
            # career plays for him and returns a 0.0 QB adjustment, and
            # the schedule-starter fallback in the matchup builder is
            # not taken (the sentinel is truthy).
            print(f"qb_overrides: no GSIS id for {name!r}; "
                  "applying as name-only override (QB adj 0.0)")
            out[team] = ("__no_gsis_id__", name)
    return out


def current_ratings(team_games: pd.DataFrame, season: int):
    """Ratings using every completed game, with prior-season carryover."""
    end_prev = len(team_games[team_games["season"] < season])
    if end_prev:
        off_p, def_p, _ = adjusted_ratings(team_games, end_prev, season - 1, {})
        prior = {t: (0.5 * off_p[t], 0.5 * def_p[t]) for t in off_p}
    else:
        prior = {}
    return adjusted_ratings(team_games, len(team_games), season, prior)


def export_power_rankings(off: dict, deff: dict, week: int) -> None:
    """Write site/data/power_rankings.json from the current team ratings.

    Read-only use of the ratings: rating = (off - deff) * PLAYS_PER_GAME,
    i.e. expected margin vs an average team on a neutral field. This is the
    same team-strength number that feeds our_margin in the weekly picks
    (before game-specific QB/weather adjustments) -- no new computation.
    Movement arrows come from the previous export when its week differs;
    mid-week re-runs of the same week keep the prior week's ranks.
    """
    from epa_ratings import PLAYS_PER_GAME  # local import: keep module import order stable
    dest = REPO / "site" / "data" / "power_rankings.json"
    prev_ranks: dict[str, int] = {}
    prev_week = None
    try:
        old = json.loads(dest.read_text())
        prev_week = old.get("week")
        if prev_week is not None and int(prev_week) != int(week):
            for t in old.get("teams", []):
                if t.get("abbr") and t.get("rank"):
                    prev_ranks[t["abbr"]] = int(t["rank"])
        elif prev_week is not None:
            # Same-week re-run: preserve the movement baseline we already have.
            for t in old.get("teams", []):
                if t.get("abbr") and t.get("prev_rank"):
                    prev_ranks[t["abbr"]] = int(t["prev_rank"])
    except Exception:
        pass
    rows = []
    for abbr in off:
        if abbr not in deff or abbr not in ABBR_TO_FULL:
            continue
        rows.append((round((off[abbr] - deff[abbr]) * PLAYS_PER_GAME, 1), abbr))
    rows.sort(reverse=True)
    teams = [
        {
            "rank": i + 1,
            "team": ABBR_TO_FULL[abbr],
            "abbr": abbr,
            "rating": pts,
            # Split ratings (additive, 2026-12-25): offensive pts/game above
            # average = off * PLAYS_PER_GAME; defensive pts/game prevented
            # vs average = -deff * PLAYS_PER_GAME (deff is negative for a
            # good defense -- it is added to the opponent's expected output).
            "off": round(off[abbr] * PLAYS_PER_GAME, 1),
            "def": round(-deff[abbr] * PLAYS_PER_GAME, 1),
            "prev_rank": prev_ranks.get(abbr),
        }
        for i, (pts, abbr) in enumerate(rows)
    ]
    out = {
        "season": SEASON,
        "week": int(week),
        "updated": pd.Timestamp.now("America/Los_Angeles").strftime("%Y-%m-%d %H:%M %Z"),
        "note": ("Model-internal predictive ratings: expected margin vs an average "
                 "team on a neutral field, before weekly QB/weather adjustments. "
                 "Not a resume ranking; moves only on game results."),
        "teams": teams,
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=2))
    print(f"Power rankings (week {week}): {len(teams)} teams -> {dest}")


def build_parlay(picks: list[dict]) -> dict | None:
    """Parlay of the week: the highest-probability picks (spread or
    total) that clear the PARLAY_MIN_PROB quality gate, up to 3.

    Entertainment only — legs are roughly independent (different games), so
    the combined probability is the product. Our model's probabilities are
    unproven (see track record), so the 'fair odds' below are the model's
    view, not a promise.
    """
    legs = []
    for p in picks:
        if p.get("result"):
            continue  # already final: never a live parlay leg on re-runs
        game = f"{p['away_abbr']} @ {p['home_abbr']}"
        if p["pick_spread"] and (p["cover_prob"] or 0) >= PARLAY_MIN_PROB:
            legs.append({
                "game": game,
                "away_abbr": p["away_abbr"], "home_abbr": p["home_abbr"],
                "market": "spread",
                "label": p["pick_spread_label"],
                "prob": p["cover_prob"],
            })
        if p["pick_total"] and (p["ou_prob"] or 0) >= PARLAY_MIN_PROB:
            legs.append({
                "game": game,
                "away_abbr": p["away_abbr"], "home_abbr": p["home_abbr"],
                "market": "total",
                "label": p["pick_total_label"],
                "prob": p["ou_prob"],
            })
    legs.sort(key=lambda l: -l["prob"])
    legs = legs[:3]
    if len(legs) < 2:
        return None
    combined = 1.0
    for l in legs:
        combined *= l["prob"]
    combined = round(combined, 3)  # round once; fair odds derive from this exact value
    return {
        "legs": legs,
        "combined_prob": combined,
        "fair_odds": fair_american(combined),
        "book_pays": BOOK_PARLAY_PAYS[len(legs)],
        "calibration": CALIBRATION_VERSION,
    }


def parlay_is_live(parlay: dict, picks: list[dict]) -> bool:
    """True once any leg's game has a result in the current picks.

    From that kickoff the parlay is a live bet and a published record: it
    must not change, even if a later line move would have dropped a leg —
    a refresh can never be allowed to eject a leg that already lost.
    """
    played = {(p["home_abbr"], p["away_abbr"]) for p in picks if p.get("result")}
    return any((leg["home_abbr"], leg["away_abbr"]) in played
               for leg in parlay.get("legs", []))


def validate_picks(picks: list[dict], parlay: dict | None,
                   locked: bool = False) -> None:
    """Recompute every display label and consistency rule from raw fields.

    Raises AssertionError on any mismatch. Called BEFORE picks.json is
    written, so a labeling bug can never reach the website — the previous
    week's file stays live instead.

    When the parlay is locked (carried over from first publish), its legs
    are a published record: labels reflect publish-time lines, so only
    structural sanity is checked, not equality with current picks.
    """
    for p in picks:
        # Labels must match a fresh recomputation (catches team/number mixups).
        assert p["pick_spread_label"] == pick_spread_label(
            p["pick_spread"], p["line_spread"], p["home_abbr"], p["away_abbr"]
        ), f"label mismatch: {p['away_abbr']} @ {p['home_abbr']}"
        assert p["pick_total_label"] == pick_total_label(
            p["pick_total"], p["line_total"]
        ), f"total label mismatch: {p['away_abbr']} @ {p['home_abbr']}"

        # The label must name the picked team, never the opponent.
        if p["pick_spread"]:
            team = p["home_abbr"] if p["pick_spread"] == "home" else p["away_abbr"]
            assert p["pick_spread_label"].startswith(team + " ") or \
                p["pick_spread_label"] == "Pick'em", \
                f"label names wrong team: {p['pick_spread_label']}"

        # Both sides' spread labels (used by the pick'em UI) must also check out.
        assert p["spread_labels"]["home"] == pick_spread_label(
            "home", p["line_spread"], p["home_abbr"], p["away_abbr"])
        assert p["spread_labels"]["away"] == pick_spread_label(
            "away", p["line_spread"], p["home_abbr"], p["away_abbr"])
        assert p["spread_labels"]["home"].startswith(p["home_abbr"] + " ") or \
            p["spread_labels"]["home"] == "Pick'em"
        assert p["spread_labels"]["away"].startswith(p["away_abbr"] + " ") or \
            p["spread_labels"]["away"] == "Pick'em"

        # Pick side must agree with the direction of the edge, and picks
        # only exist past the minimum edge thresholds.
        se, te = p["spread_edge"], p["total_edge"]
        if p["pick_spread"]:
            assert abs(se) >= 0.5, "spread pick below 0.5pt threshold"
            assert (se > 0) == (p["pick_spread"] == "home"), "spread pick wrong side"
            assert p["cover_prob"] is not None and 0.5 <= p["cover_prob"] <= 1.0
            # win_prob (2026-12-16): checked only when present -- frozen
            # cards published before the field existed keep their exact
            # published shape and must still validate.
            if p.get("win_prob") is not None:
                signed = p["our_spread"] if p["pick_spread"] == "home" \
                    else -p["our_spread"]
                assert 0.0 < p["win_prob"] < 1.0, "win_prob out of (0, 1)"
                assert abs(p["win_prob"]
                           - round(normal_cdf(signed / MARGIN_SD), 3)) < 0.0011, \
                    "win_prob disagrees with our_spread / MARGIN_SD"
        else:
            assert abs(se) < 0.5 and p["cover_prob"] is None
            assert p.get("win_prob") is None
        # Straight-up pick (2027-01-01): checked only when present --
        # frozen cards published before the fields existed keep their
        # exact published shape and must still validate.
        if p.get("su_pick") is not None:
            assert p["su_pick"] == ("home" if p["our_spread"] >= 0 else "away"), \
                "su_pick disagrees with the sign of our_spread"
            assert 0.5 <= p["su_prob"] < 1.0, "su_prob out of [0.5, 1)"
            assert abs(p["su_prob"]
                       - round(normal_cdf(abs(p["our_spread"]) / MARGIN_SD), 3)) < 0.0011, \
                "su_prob disagrees with |our_spread| / MARGIN_SD"
        if p["pick_total"]:
            assert abs(te) >= 1.0, "total pick below 1pt threshold"
            assert (te > 0) == (p["pick_total"] == "over"), "total pick wrong side"
            assert p["ou_prob"] is not None and 0.5 <= p["ou_prob"] <= 1.0
            assert not p.get("pick_total_note"), "picked total should not carry a skip note"
        else:
            assert p["ou_prob"] is None
            if p.get("pick_total_note"):
                # circuit breaker: extreme disagreement, skipped deliberately
                assert abs(te) > TOTAL_CIRCUIT, "skip note without extreme edge"
            else:
                assert abs(te) < 1.0, "missing total pick without reason"

    if parlay:
        assert 2 <= len(parlay["legs"]) <= 3, "parlay must have 2-3 legs"
        by_game = {(p["home_abbr"], p["away_abbr"]): p for p in picks}
        prod = 1.0
        for leg in parlay["legs"]:
            if not locked:
                # Fresh parlay: legs must match the current picks exactly.
                p = by_game[(leg["home_abbr"], leg["away_abbr"])]
                key = "pick_spread_label" if leg["market"] == "spread" else "pick_total_label"
                assert leg["label"] == p[key], f"parlay leg label wrong: {leg}"
                probkey = "cover_prob" if leg["market"] == "spread" else "ou_prob"
                assert leg["prob"] == p[probkey] and leg["prob"] is not None
            else:
                # Locked parlay: published record, labels are from publish
                # time — only structural sanity still applies.
                assert leg["prob"] is not None and 0.5 <= leg["prob"] <= 1.0, \
                    f"locked parlay leg prob out of range: {leg}"
            prod *= leg["prob"]
        assert abs(prod - parlay["combined_prob"]) < 0.002, "parlay combined prob wrong"
        assert parlay["fair_odds"] == fair_american(parlay["combined_prob"])
        assert parlay["book_pays"] == BOOK_PARLAY_PAYS[len(parlay["legs"])]


def main() -> None:
    team_games = load_team_games([2021, 2022, 2023, 2024, 2025, 2026])
    off, deff, pace = current_ratings(team_games, SEASON)
    qb_plays = load_qb_plays([2021, 2022, 2023, 2024, 2025, 2026])

    sched = pd.read_parquet(DATA / "schedules_games.parquet")
    played_weeks = sorted(
        team_games[team_games["season"] == SEASON]["week"].unique())
    latest = max(played_weeks)
    # Only advance past the latest week with finals when every game in it
    # is final. Advancing blindly on max(played)+1 skips the rest of a week
    # whenever a mid-week game (e.g. Thursday night) goes final before the
    # Sunday slate — which is exactly when the mid-week re-run path fires
    # (see the Lamar Jackson injury-watch cron).
    latest_sched = sched[(sched["season"] == SEASON)
                         & (sched["week"] == latest)]
    if latest_sched["home_score"].notna().all():
        next_week = latest + 1
    else:
        next_week = latest
    print(f"week: {next_week} (latest week with finals: {latest})")
    upcoming = sched[(sched["season"] == SEASON)
                     & (sched["week"] == next_week)].copy()
    upcoming = upcoming[upcoming["spread_line"].notna()]

    # Grading the nightly merge already wrote into the current picks.json.
    # A mid-week re-run regenerates the same week's slate, so carry those
    # graded results over by game identity (teams + gameday) instead of
    # wiping the final games' badges until the next merge. A final score
    # doesn't change because the betting line moved.
    old_doc = {}
    try:
        old_doc = json.loads(
            (REPO / "site" / "data" / "picks.json").read_text())
    except Exception:
        pass
    old_results = {}
    for p in old_doc.get("picks", []):
        old_results[(p["home_abbr"], p["away_abbr"],
                     p.get("gameday"))] = p

    # QB adjustments: schedule QBs, with manual overrides for mid-week news.
    qb_over = load_qb_overrides(SEASON, next_week)
    qb_over_ids = {t: qid for t, (qid, _) in qb_over.items()}
    qb_over_names = {t: nm for t, (_, nm) in qb_over.items()}
    matchups = []
    for _, g in upcoming.sort_values("gameday").iterrows():
        hq = qb_over_ids.get(g["home_team"])
        if not hq and pd.notna(g["home_qb_id"]):
            hq = str(g["home_qb_id"])
        aq = qb_over_ids.get(g["away_team"])
        if not aq and pd.notna(g["away_qb_id"]):
            aq = str(g["away_qb_id"])
        matchups.append((g["home_team"], g["away_team"], hq, aq))
    qadj = qb_adjustments(qb_plays, team_games, len(team_games), SEASON, matchups)

    # EPA->points constant: combined offensive EPA/game ≈ 0, so the constant
    # is just the trailing average total. Calibrate on completed games.
    # Uses the UNDAMPED sums (off_epa_raw): turnover damping applies to the
    # ratings, not to this constant — the tested spec (2026-10-12 adoption).
    done = team_games[team_games["season"] == SEASON]
    per_game_epa = done.groupby("game_id")["off_epa_raw"].sum()
    sched_done = sched[(sched["season"] == SEASON) & sched["home_score"].notna()]
    avg_total = (sched_done["home_score"] + sched_done["away_score"]).mean()
    epa_const = float(avg_total - per_game_epa.mean())

    picks = []
    # Wind: forecast at kickoff per outdoor stadium (one API call per
    # stadium-date; failures -> None -> no adjustment, never a crash).
    wx_games = [{"home_team": g["home_team"], "gameday": str(g["gameday"]),
                 "gametime": str(g.get("gametime") or "13:00")}
                for _, g in upcoming.iterrows()]
    kickoff_winds = fetch_kickoff_winds(wx_games)
    for _, g in upcoming.sort_values("gameday").iterrows():
        home, away = g["home_team"], g["away_team"]
        # Freeze rule (see module docstring): a game that has already
        # kicked off keeps its previously published card byte-for-byte.
        # Only unstarted games regenerate.
        old = old_results.get((home, away, str(g["gameday"])))
        if old and (old.get("result")
                    or kickoff_passed(str(g["gameday"]), g.get("gametime"))):
            picks.append(old)
            print(f"  frozen as published (already kicked off): "
                  f"{away} @ {home}")
            continue
        if home not in off or away not in off:
            continue
        exp_home_off = off[home] + deff[away] + qadj.get(home, 0.0)
        exp_away_off = off[away] + deff[home] + qadj.get(away, 0.0)
        # Expected pace: average of the two teams' trailing plays/game.
        # Totals = efficiency x pace, not efficiency x a league constant.
        exp_plays = (pace.get(home, PLAYS_PER_GAME)
                     + pace.get(away, PLAYS_PER_GAME)) / 2
        # All spreads expressed as HOME MARGIN: positive = home favored.
        # (nflverse spread_line already uses this convention.)
        our_margin = (exp_home_off - exp_away_off) * exp_plays + HOME_EDGE_PTS
        line_margin = float(g["spread_line"])
        our_total = (exp_home_off + exp_away_off) * exp_plays + epa_const
        # Wind adjustment (outdoor stadiums only): high wind suppresses
        # scoring ~1 pt per mph above 10, capped at -8. Calibrated on
        # 2021-2024 walk-forward totals; uses forecast wind at kickoff.
        wind_mph = kickoff_winds.get((home, str(g["gameday"])))
        wind_adj = wind_total_adjustment(wind_mph, home)
        our_total += wind_adj
        # Indoor adjustment: domes / retractable roofs play ~3 pts higher
        # than the model expects (perfect conditions, fast track).
        # Calibrated 2026-10-02 on 2021-2024 walk-forward totals.
        indoor_adj = indoor_total_adjustment(home)
        our_total += indoor_adj
        line_total = float(g["total_line"])

        # Round BEFORE thresholding: published edges are 0.1-rounded, and
        # validation checks those published values. Thresholding on raw
        # edges could disagree with the stored edges — e.g. a 0.96-pt raw
        # total edge rounds to 1.0 but never got a pick (2026-10-06 Week 5).
        spread_edge = round(our_margin - line_margin, 1)  # >0: we like home more than line
        total_edge = round(our_total - line_total, 1)     # >0: we like over more than line

        pick_side = ("home" if spread_edge > 0 else "away") if abs(spread_edge) >= 0.5 else None
        pick_total = ("over" if total_edge > 0 else "under") if abs(total_edge) >= 1.0 else None
        pick_total_note = None
        if pick_total and abs(total_edge) > TOTAL_CIRCUIT:
            # Extreme disagreement with an efficient market is more likely
            # our error than our edge — skip instead of publishing
            # false confidence.
            pick_total = None
            pick_total_note = ("No play — our number is too far from the "
                               "market to trust.")
        # P(our picked side covers) starts as Phi(|edge| / sd): how far our
        # number sits from the line, in units of typical game noise. Totals
        # use their own calibrated noise (TOTAL_SD), not the margin's.
        # The raw Phi probabilities are systematically overconfident
        # (2026-10-09 calibration check: a published 77% hits ~45%), so they
        # go through the empirical recalibration curve before display.
        # Picks (edge-threshold based) are unchanged -- only the displayed
        # probability is recalibrated.
        cover_prob = recalibrate(normal_cdf(abs(spread_edge) / MARGIN_SD),
                                 "nfl", "ats")
        ou_prob = recalibrate(normal_cdf(abs(total_edge) / TOTAL_SD),
                              "nfl", "totals")
        # Stored straight-up win probability for the picked team (added
        # 2026-12-16, Bryant-approved): Phi(signed model margin / MARGIN_SD)
        # computed from the published our_spread. RAW -- the recalibration
        # curves map cover probabilities, a different question, so they do
        # not apply here. > 0.5 exactly when the model makes the picked
        # team the favorite, < 0.5 for an underdog pick. None when there
        # is no spread pick, mirroring cover_prob. Stored so a future
        # walk-forward study can certify (or not) a high-confidence SU
        # tier from graded samples of new boards; the field alone
        # certifies nothing.
        win_prob = None
        if pick_side:
            picked_margin = (1 if pick_side == "home" else -1) \
                * round(our_margin, 1)
            win_prob = normal_cdf(picked_margin / MARGIN_SD)

        # Straight-up pick (added 2027-01-01, Bryant-requested): the model
        # favorite in EVERY game, spread pick or not -- the side our number
        # favors outright, with Phi(|our_spread| / MARGIN_SD) as its win
        # probability. Distinct from win_prob above, which is the ATS-picked
        # team's win probability and stays null on no-play games. RAW, like
        # win_prob: the recalibration curves map cover probabilities.
        su_pick = "home" if our_margin >= 0 else "away"
        su_prob = normal_cdf(abs(round(our_margin, 1)) / MARGIN_SD)

        pick = {
            "away": ABBR_TO_FULL.get(away, away),
            "home": ABBR_TO_FULL.get(home, home),
            "away_abbr": away, "home_abbr": home,
            "gameday": str(g["gameday"]),
            "weekday": g["weekday"],
            # home-margin convention: positive = home favored
            "line_spread": round(line_margin, 1),
            "line_total": line_total,
            "our_spread": round(our_margin, 1),
            "our_total": round(our_total, 1),
            "spread_edge": round(spread_edge, 1),
            "total_edge": round(total_edge, 1),
            "qb_adj_home": round(qadj.get(home, 0.0) * exp_plays, 1),
            "qb_adj_away": round(qadj.get(away, 0.0) * exp_plays, 1),
            "wind_mph": round(wind_mph) if wind_mph is not None else None,
            "wind_adj_pts": round(wind_adj, 1),
            "indoor_adj_pts": round(indoor_adj, 1),
            "pick_spread": pick_side,
            "pick_total": pick_total,
            "pick_total_note": pick_total_note,
            "pick_spread_label": pick_spread_label(pick_side, line_margin, home, away),
            "pick_total_label": pick_total_label(pick_total, line_total),
            # Both sides' spread text, generator-owned, for the pick'em UI.
            "spread_labels": {
                "home": pick_spread_label("home", line_margin, home, away),
                "away": pick_spread_label("away", line_margin, home, away),
            },
            "cover_prob": round(cover_prob, 3) if pick_side else None,
            "win_prob": round(win_prob, 3) if pick_side else None,
            "su_pick": su_pick,
            "su_prob": round(su_prob, 3),
            "ou_prob": round(ou_prob, 3) if pick_total else None,
            "home_qb": qb_over_names.get(g["home_team"]) or g.get("home_qb_name"),
            "away_qb": qb_over_names.get(g["away_team"]) or g.get("away_qb_name"),
        }
        # No result carry-over at this point: a game with a result has
        # kicked off, so the freeze above already kept its published
        # card verbatim. An unstarted game has no result to carry.
        picks.append(pick)

    # Parlay consistency rule (Bryant, 2026-10-19): the parlay must never
    # contain a pick the card currently shows as no play. Before any leg
    # kicks off, every refresh rebuilds the parlay from the CURRENT picks,
    # so when a line move kills a pick (Week 6: PIT@TB's total fell from
    # 40.5 to 39.5, onto our 39.4, and the card went to no play), the leg
    # leaves with it and the next-best current play takes its place. Once
    # any leg's game has kicked off, the parlay freezes as published — a
    # live bet is a record, and no refresh may rewrite it. A calibration
    # change still rebuilds a not-yet-live parlay once, so the site never
    # displays probabilities from a superseded formula.
    old_parlay = old_doc.get("parlay")
    same_week = (old_doc.get("season") == SEASON
                 and old_doc.get("week") == int(next_week)
                 and old_parlay
                 and old_parlay.get("calibration") == CALIBRATION_VERSION)
    if same_week and parlay_is_live(old_parlay, picks):
        parlay = old_parlay
        parlay_locked = True
        print("Parlay live (a leg has kicked off) — frozen as published.")
    else:
        parlay = build_parlay(picks)
        parlay_locked = False
        if same_week:
            print("Parlay rebuilt from current picks (consistency rule).")
        elif old_parlay:
            print("Parlay rebuilt under new calibration (methodology change).")
    validate_picks(picks, parlay, locked=parlay_locked)  # fail loudly BEFORE publishing, never after
    out = {
        "season": SEASON, "week": int(next_week),
        "generated": pd.Timestamp.now("America/Los_Angeles").strftime("%Y-%m-%d %H:%M %Z"),
        "disclaimer": ("Model probabilities for entertainment. Our backtest shows "
                       "no edge vs the closing line — track record published openly."),
        "parlay": parlay,
        "picks": picks,
    }
    dest = REPO / "site" / "data" / "picks.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=2))
    print(f"Week {next_week}: {len(picks)} games -> {dest}")
    export_power_rankings(off, deff, int(next_week))
    if out["parlay"]:
        print("Parlay of the week:")
        for l in out["parlay"]["legs"]:
            print(f"  {l['label']} ({l['game']}) {l['prob']:.0%}")
        pl = out["parlay"]
        print(f"  combined {pl['combined_prob']:.1%} · fair {pl['fair_odds']} · book pays {pl['book_pays']}")
    for p in picks:
        s = (f"{p['away_abbr']} @ {p['home_abbr']}: line {p['line_spread']:+} / {p['line_total']}, "
             f"ours {p['our_spread']:+} / {p['our_total']:.0f}")
        if p["pick_spread"]:
            s += f"  PICK {p['pick_spread']} {p['cover_prob']:.0%}"
        print(s)


if __name__ == "__main__":
    main()
