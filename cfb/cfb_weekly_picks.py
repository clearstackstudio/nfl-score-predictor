"""Weekly CFB picks: current PPA ratings -> this week's games.

Builds opponent-adjusted PPA ratings from all completed games (exactly
like the backtest), pulls the upcoming week's schedule + closing lines
live from the CFBD API, and writes site/data/cfb_picks.json.

The market line is never an input — only the benchmark.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))
from cfb_ratings import (CARRYOVER, HOME_EDGE_PTS, PLAYS_PER_GAME, REPO,
                         adjusted_ratings, load_team_games, predict)
from recalibration import recalibrate, CALIBRATION_VERSION

DATA = REPO / "data" / "cfb"
SEASON = 2026


def normal_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def fair_american(p: float) -> str:
    if p > 0.5:
        return f"-{round(100 * p / (1 - p))}"
    if p < 0.5:
        return f"+{round(100 * (1 - p) / p)}"
    return "+100"


BOOK_PARLAY_PAYS = {2: "+260", 3: "+600"}

# Total circuit breaker (same idea as the NFL model): if our total is more
# than this many points from the market total, publish no total pick. An
# extreme disagreement is more likely our model being wrong than the market
# being wrong. Scaled from the NFL's 7.0 by the backtest total residual SD
# (18.71 vs 15.4).
TOTAL_CIRCUIT = 8.5

# Parlay publication: STOPPED 2026-10-12 (Bryant, adopting the CFB
# improvement diagnostic). Over 185 simulated weeks (2014-2025) every leg
# policy lost 13-26% ROI: the leg pools are sub-breakeven and the
# recalibrated probabilities carry no ranking signal. Flip back to True
# only if a future pre-registered study validates a leg pool.
PUBLISH_PARLAY = False

# CFB wind hinge (adopted 2026-10-12 with the totals shrinkage, same
# diagnostic): subtract 1.0 pt per mph above 12, capped at 4, outdoor
# non-neutral games only. Walk-forward fit chose (12, 1.0, 4) in all 10
# evaluation years; it removes most of the model's +4.3-pt over-prediction
# at >=15 mph. The NFL hinge (10, 1.0, 8) was tested on CFB and
# overcorrects -- do not port it here.
WIND_THRESHOLD_MPH = 12.0
WIND_SLOPE = 1.0
WIND_CAP_PTS = 4.0
_STADIUMS = None


def wind_adjustment(home: str, neutral: bool, start_utc: str):
    """(wind_mph, adj_pts) for a game; (None, 0.0) when not applicable.

    Forecast wind at kickoff from Open-Meteo at the home stadium.
    Any failure (no stadium match, dome, neutral site, fetch error)
    degrades gracefully to no adjustment -- weather never blocks picks.
    """
    global _STADIUMS
    try:
        if neutral or not start_utc:
            return None, 0.0
        if _STADIUMS is None:
            _STADIUMS = json.loads(
                (Path(__file__).resolve().parent / "cfb_stadiums.json")
                .read_text())
        stad = _STADIUMS.get(home)
        if not stad or stad.get("dome"):
            return None, 0.0
        import urllib.request
        kickoff = pd.Timestamp(start_utc)
        if kickoff.tzinfo is None:
            kickoff = kickoff.tz_localize("UTC")
        day = kickoff.strftime("%Y-%m-%d")
        url = ("https://api.open-meteo.com/v1/forecast"
               f"?latitude={stad['lat']}&longitude={stad['lon']}"
               "&hourly=wind_speed_10m&wind_speed_unit=mph&timezone=UTC"
               f"&start_date={day}&end_date={day}")
        with urllib.request.urlopen(url, timeout=15) as r:
            hourly = json.load(r)["hourly"]
        times = hourly["time"]
        idx = min(range(len(times)),
                  key=lambda i: abs(pd.Timestamp(times[i], tz="UTC") - kickoff))
        wind = float(hourly["wind_speed_10m"][idx])
        adj = -min(WIND_CAP_PTS, max(0.0, wind - WIND_THRESHOLD_MPH) * WIND_SLOPE)
        return round(wind, 1), round(adj, 1)
    except Exception as e:
        print(f"  wind lookup failed for {home}: {e}")
        return None, 0.0


def _gameday_et(start: str) -> dict:
    """Map CFBD's UTC startDate to the US-Eastern calendar date + weekday.

    Without this, Thursday 8pm CT kickoffs (Friday 01:00 UTC) display as
    Friday. Eastern covers the continental-US viewing audience; Hawai'i
    home games are the known edge case.
    """
    try:
        dt = pd.Timestamp(start)
        if dt.tzinfo is None:
            dt = dt.tz_localize("UTC")
        et = dt.tz_convert("America/New_York")
        return {"gameday": et.strftime("%Y-%m-%d"),
                "weekday": et.strftime("%A")}
    except Exception:
        return {"gameday": str(start)[:10], "weekday": ""}


def _started(start: str, now: pd.Timestamp) -> bool:
    """True once a game's CFBD startDate (UTC) is not in the future.

    Start-time guard (2026-12-13): a kicked-off game that CFBD has not
    yet marked completed must be frozen, not regenerated with fresh
    in-game lines. An unparseable startDate returns False (regenerate)
    rather than freezing on a guess.
    """
    try:
        dt = pd.Timestamp(start)
        if dt.tzinfo is None:
            dt = dt.tz_localize("UTC")
        return bool(dt <= now)
    except Exception:
        return False


def pick_spread_label(pick_side, line_margin, home, away):
    if not pick_side:
        return None
    team = home if pick_side == "home" else away
    margin = line_margin if pick_side == "home" else -line_margin
    if abs(margin) < 0.05:
        return "Pick'em"
    return f"{team} -{margin:g}" if margin > 0 else f"{team} +{-margin:g}"


def pick_total_label(pick_total, line_total):
    if not pick_total:
        return None
    return f"{'Over' if pick_total == 'over' else 'Under'} {line_total:g}"


def current_ratings(team_games: pd.DataFrame, season: int):
    end_prev = len(team_games[team_games["season"] < season])
    if end_prev:
        off_p, def_p, _ = adjusted_ratings(team_games, end_prev, season - 1, {})
        prior = {t: (CARRYOVER * off_p[t], CARRYOVER * def_p[t]) for t in off_p}
    else:
        prior = {}
    return adjusted_ratings(team_games, len(team_games), season, prior)


def export_power_rankings(off: dict, deff: dict, week: int,
                          note: str | None = None) -> None:
    """Write site/data/cfb_power_rankings.json from the current PPA ratings.

    Read-only use of the ratings: rating = (off - deff) * PLAYS_PER_GAME,
    i.e. expected margin vs an average FBS team on a neutral field. This is
    the same team-strength number predict() builds its margin from (predict
    uses the two teams' own pace; the table uses the league-standard
    PLAYS_PER_GAME so every row shares one unit) -- no new computation.
    Movement arrows come from the previous export when its week differs;
    same-week re-runs keep the prior week's ranks (mirrors the NFL export
    in src/weekly_picks.py). CFB team names are their own abbreviations
    here, matching the picks JSON convention.
    """
    dest = REPO / "site" / "data" / "cfb_power_rankings.json"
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
    for team in off:
        if team not in deff:
            continue
        rows.append((round((off[team] - deff[team]) * PLAYS_PER_GAME, 1), team))
    rows.sort(key=lambda r: (-r[0], r[1]))
    teams = [
        {
            "rank": i + 1,
            "team": team,
            "abbr": team,
            "rating": pts,
            "prev_rank": prev_ranks.get(team),
        }
        for i, (pts, team) in enumerate(rows)
    ]
    out = {
        "sport": "cfb",
        "season": SEASON,
        "week": int(week),
        "updated": pd.Timestamp.now("America/Los_Angeles").strftime("%Y-%m-%d %H:%M %Z"),
        "note": note or ("Model-internal predictive ratings: expected margin vs an "
                 "average FBS team on a neutral field, before game-specific "
                 "weather adjustments. Not a resume ranking; moves only on "
                 "game results."),
        "teams": teams,
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=2))
    print(f"CFB power rankings (week {week}): {len(teams)} teams -> {dest}")


# Verified 2026-10-01 against completed CFBD games: the raw /lines spread
# is an AWAY margin (spread > 0 means the away team is favored). Negate to
# get a home margin (positive = home favored), matching the convention used
# in fetch_cfb.py ingestion, the backtest, grading, and the site.
RAW_SPREAD_SIGN = -1.0


def verify_spread_convention() -> None:
    """Loud sanity check: stored line_spread must correlate positively with
    actual home margin. Raises if CFBD ever changes its convention, so we
    fail visibly instead of silently flipping every pick."""
    import numpy as np
    g = pd.read_parquet(DATA / "cfb_games.parquet")
    g = g.dropna(subset=["line_spread", "home_score", "away_score"]).head(2000)
    if len(g) < 50:
        print("spread check skipped: not enough graded games yet")
        return
    m = (g["home_score"] - g["away_score"]).to_numpy()
    s = g["line_spread"].to_numpy()
    corr = float(np.corrcoef(s, m)[0, 1])
    print(f"spread convention check: corr(line_spread, home margin)={corr:+.2f}")
    if corr < 0.5:
        raise RuntimeError(
            f"spread convention broken (corr={corr:+.2f}); CFBD may have "
            "changed its spread sign. Refusing to generate picks.")


def fetch_upcoming_week(season: int):
    """Week with the next unplayed games: schedule + lines, live from the API.

    Returns (board_week, sched, lines, season_type, cfbd_week). board_week
    is the sequence number published in cfb_picks.json (the site sorts and
    labels weeks numerically); cfbd_week + season_type say where the games
    actually live at CFBD, whose week numbers restart at 1 for the
    postseason. The two differ only for the bowl board.

    The latest week with completed games is usually still in progress
    (midweek games go final days before Saturday), so only advance past it
    when every game in it is final. Advancing blindly on max(played)+1
    skipped an entire Saturday slate on 2026-10-08 after 3 Wednesday
    games went final.

    Postseason (added 2026-12-18): when the regular-season candidate week
    has no un-tipped games left, probe postseason week 1 and build the
    bowl board from it. Before this, the generator advanced to a
    regular-season week 16 that does not exist and published an empty
    board over the Week 15 Army-Navy card. Games that already kicked off
    (3 bowls were final and a 4th in progress before the board ever
    existed) are handled by main()'s start-time guard: they are frozen
    out, never published retroactively.
    """
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from fetch_cfb import get_client
    import cfbd
    from cfbd.api import games_api, betting_api
    client = get_client()
    ga, ba = games_api.GamesApi(client), betting_api.BettingApi(client)

    def games_for(week, season_type):
        try:
            return [x.to_dict() for x in ga.get_games(
                year=season, week=week, season_type=season_type,
                classification="fbs")]
        except Exception as e:
            print(f"  games w{week} {season_type}: {e}")
            return []

    def lines_for(week, season_type):
        out = {}
        try:
            for l in ba.get_lines(year=season, week=week,
                                  season_type=season_type):
                d = l.to_dict()
                out[d["id"]] = d
        except Exception as e:
            print(f"  lines w{week} {season_type}: {e}")
        return out

    def un_tipped(games):
        now = pd.Timestamp.now("UTC")
        return [g for g in games
                if not g.get("completed")
                and not _started(g.get("startDate", ""), now)]

    team_games = load_team_games()
    played = team_games[team_games["season"] == season]["week"].unique()
    latest = int(max(played)) if len(played) else 1
    probe = games_for(latest, "regular")
    if any(not g.get("completed") for g in probe):
        next_week = latest
    else:
        next_week = latest + 1
    print(f"next week: {next_week} (latest week with finals: {latest})")

    sched = probe if next_week == latest else games_for(next_week, "regular")
    if un_tipped(sched):
        return next_week, sched, lines_for(next_week, "regular"), \
            "regular", next_week

    post = games_for(1, "postseason")
    if post:
        print(f"regular week {next_week} has no un-tipped games; building "
              f"the bowl board from postseason week 1 ({len(post)} games, "
              f"{len(un_tipped(post))} un-tipped)")
        return next_week, post, lines_for(1, "postseason"), "postseason", 1
    return next_week, sched, lines_for(next_week, "regular"), \
        "regular", next_week


def main() -> None:
    team_games = load_team_games()
    off, deff, pace = current_ratings(team_games, SEASON)
    verify_spread_convention()
    sign = RAW_SPREAD_SIGN

    try:
        cfg = json.loads((DATA / "cfb_backtest.json").read_text())
        margin_sd = cfg["margin_sd"]
        total_sd = cfg.get("total_sd", 12.0)
    except FileNotFoundError:
        margin_sd, total_sd = 16.5, 12.0
        print("no backtest calibration found; using default SDs")

    next_week, sched, lines, season_type, cfbd_week = \
        fetch_upcoming_week(SEASON)
    export_power_rankings(off, deff, int(next_week))

    done = pd.read_parquet(DATA / "cfb_games.parquet")
    done = done[(done["season"] == SEASON) & done["home_score"].notna()]
    epa_const = float((done["home_score"] + done["away_score"]).mean()) \
        if len(done) else 58.0

    import statistics
    picks = []
    # Start-time guard (2026-12-13): a game that has kicked off but is
    # not yet marked completed is frozen, same as a completed game --
    # the carry-over below preserves its published card instead of this
    # loop regenerating it with fresh (in-game) lines. Bowl season's
    # weekday daytime kickoffs are the case this protects.
    frozen_keys = set()
    now_utc = pd.Timestamp.now("UTC")
    for g in sched:
        if g.get("completed") or _started(g.get("startDate", ""), now_utc):
            frozen_keys.add((g["awayTeam"], g["homeTeam"]))
            continue
        if g.get("homeClassification") != "fbs" or g.get("awayClassification") != "fbs":
            continue
        home, away = g["homeTeam"], g["awayTeam"]
        ln = lines.get(g["id"], {}).get("lines", []) or []
        spreads = [float(x["spread"]) for x in ln if x.get("spread") is not None]
        totals = [float(x["overUnder"]) for x in ln if x.get("overUnder") is not None]
        if not spreads or not totals:
            continue
        line_margin = sign * statistics.median(spreads)
        line_total = statistics.median(totals)
        pr = predict(off, deff, pace, home, away, bool(g.get("neutralSite")), epa_const)
        if pr is None:
            continue
        our_margin, our_total = pr
        # Wind hinge on the total (outdoor, non-neutral only; see constants).
        wind_mph, wind_adj = wind_adjustment(home, bool(g.get("neutralSite")),
                                             g.get("startDate", ""))
        our_total += wind_adj
        spread_edge = our_margin - line_margin
        total_edge = our_total - line_total
        pick_side = ("home" if spread_edge > 0 else "away") \
            if abs(spread_edge) >= 0.5 else None
        pick_total = ("over" if total_edge > 0 else "under") \
            if abs(total_edge) >= 1.0 else None
        # Raw Phi(|edge|/sd) probabilities are systematically overconfident
        # (2026-10-09 calibration check) -- the empirical curve makes the
        # published number mean what it says. Picks (threshold-based) are
        # unchanged; only the displayed probability is recalibrated.
        cover_prob = recalibrate(normal_cdf(abs(spread_edge) / margin_sd),
                                 "cfb", "ats")
        ou_prob = recalibrate(normal_cdf(abs(total_edge) / total_sd),
                              "cfb", "totals")
        # Stored straight-up win probability for the picked team (added
        # 2026-12-16, Bryant-approved; mirrors the NFL field of the same
        # name): Phi(signed model margin / margin_sd) computed from the
        # published our_spread. RAW -- the recalibration curves map cover
        # probabilities, a different question, so they do not apply here.
        # > 0.5 exactly when the model makes the picked team the
        # favorite, < 0.5 for an underdog pick. None when there is no
        # spread pick, mirroring cover_prob. Stored so a future
        # walk-forward study can certify (or not) a high-confidence SU
        # tier from graded samples of new boards; the field alone
        # certifies nothing.
        win_prob = None
        if pick_side:
            picked_margin = (1 if pick_side == "home" else -1) \
                * round(our_margin, 1)
            win_prob = normal_cdf(picked_margin / margin_sd)

        # Straight-up pick (added 2027-01-01, Bryant-requested; mirrors
        # the NFL fields): the model favorite in EVERY game, spread pick
        # or not, with Phi(|our_spread| / margin_sd) as its win
        # probability. Distinct from win_prob, which is the ATS-picked
        # team's win probability and stays null on no-play games.
        su_pick = "home" if our_margin >= 0 else "away"
        su_prob = normal_cdf(abs(round(our_margin, 1)) / margin_sd)

        # Total circuit breaker: extreme disagreement with the market is a
        # model-error signal, not an edge. Suppress the pick but still show
        # both numbers so the disagreement is visible.
        total_note = None
        if pick_total and abs(total_edge) > TOTAL_CIRCUIT:
            pick_total = None
            ou_prob = None
            total_note = ("No play — our total is too far from the market "
                          "to trust.")
        picks.append({
            "away": away, "home": home,
            "away_abbr": away, "home_abbr": home,
            # CFBD startDate is UTC; Thursday-night games would otherwise
            # display as Friday. Convert to US Eastern for the date shown.
            **_gameday_et(g.get("startDate", "")),
            "neutral": bool(g.get("neutralSite")),
            "line_spread": round(line_margin, 1),
            "line_total": line_total,
            "our_spread": round(our_margin, 1),
            "our_total": round(our_total, 1),
            "wind_mph": wind_mph,
            "wind_adj_pts": wind_adj,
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
            "win_prob": round(win_prob, 3) if pick_side else None,
            "su_pick": su_pick,
            "su_prob": round(su_prob, 3),
            "ou_prob": round(ou_prob, 3) if pick_total else None,
        })

    # Graded carry-over + parlay lock: the nightly merge writes finals into
    # cfb_picks.json, but this script regenerates only upcoming games. A
    # mid-week re-run must not wipe the week's graded badges — and the
    # published parlay is a public record, so re-runs keep it exactly as
    # published instead of silently swapping legs as lines move.
    old_doc = {}
    try:
        old_doc = json.loads((REPO / "site" / "data" / "cfb_picks.json").read_text())
    except Exception:
        pass
    same_week = (old_doc.get("sport") == "cfb"
                 and old_doc.get("season") == SEASON
                 and old_doc.get("week") == next_week)
    if same_week:
        have = {(p["away"], p["home"]) for p in picks}
        for op in old_doc.get("picks", []):
            key = (op["away"], op["home"])
            if key in have:
                continue
            if op.get("result") or key in frozen_keys:
                # Already final, or kicked off and still in progress:
                # keep the published card exactly as published.
                picks.append(op)

    # Empty-board guard (2026-12-18): never overwrite a published board
    # that has games with an empty one. The postseason break this guards
    # against advanced to a nonexistent regular-season week and wiped the
    # Week 15 Army-Navy card with a 0-game board; a zero-pick generation
    # is a data/feed failure (or every game already kicked off, in which
    # case the existing board is the right one to keep), never a
    # legitimate publish.
    if not picks and old_doc.get("picks"):
        raise RuntimeError(
            f"refusing to overwrite a {len(old_doc['picks'])}-game "
            f"week-{old_doc.get('week')} board with an empty "
            f"week-{next_week} board ({season_type} w{cfbd_week})")

    if not PUBLISH_PARLAY:
        parlay = None
    # Methodology-aware parlay lock: a calibration change rebuilds the parlay
    # once so the site never displays probabilities from a superseded formula.
    elif (same_week and old_doc.get("parlay")
            and old_doc["parlay"].get("calibration") == CALIBRATION_VERSION):
        parlay = old_doc["parlay"]
        print("Parlay locked at first publish — carrying over.")
    else:
        # Parlay of the week: 3 highest-probability legs.
        legs = []
        for p in picks:
            if p.get("result") or (p["away"], p["home"]) in frozen_keys:
                continue  # already started: never a live parlay leg
            game = f"{p['away']} @ {p['home']}"
            if p["pick_spread"]:
                legs.append({"game": game, "market": "spread",
                             "label": p["pick_spread_label"], "prob": p["cover_prob"]})
            if p["pick_total"]:
                legs.append({"game": game, "market": "total",
                             "label": p["pick_total_label"], "prob": p["ou_prob"]})
        legs.sort(key=lambda l: -l["prob"])
        legs = legs[:3]
        parlay = None
        if len(legs) >= 2:
            combined = round(math.prod(l["prob"] for l in legs), 3)
            parlay = {"legs": legs, "combined_prob": combined,
                      "fair_odds": fair_american(combined),
                      "book_pays": BOOK_PARLAY_PAYS[len(legs)],
                      "calibration": CALIBRATION_VERSION}

    out = {
        "sport": "cfb", "season": SEASON, "week": next_week,
        # Where this board's games live at CFBD (week numbers restart at
        # 1 for the postseason); the merge/grade scripts fetch finals
        # with these, defaulting to regular/week for pre-existing boards.
        "season_type": season_type, "cfbd_week": cfbd_week,
        "generated": pd.Timestamp.now("America/Los_Angeles").strftime("%Y-%m-%d %H:%M %Z"),
        "disclaimer": ("Model probabilities for entertainment. Our backtest shows "
                       "no proven edge vs the closing line — track record published openly."),
        "parlay": parlay,
        "picks": picks,
    }
    dest = REPO / "site" / "data" / "cfb_picks.json"
    dest.write_text(json.dumps(out, indent=2))
    print(f"Week {next_week}: {len(picks)} games -> {dest}")


if __name__ == "__main__":
    main()
