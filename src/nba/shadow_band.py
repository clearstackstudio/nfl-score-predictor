"""Shadow NBA band watch -- bookkeeping ONLY. Never writes outside
data/shadow/nba_band/ (gitignored via data/.gitignore). Reads
site/data/nba_season_2027.json read-only. Nothing here feeds the
model, the picks, or the site.

Purpose: Model Improvement Program Phase 2 #1 (pre-registration
FROZEN 2026-12-18 13:08 PST, Bryant approved 2026-12-18; goal files:
nba-band-leak-phase2-prereg-2026-12-18.md). The all-sport diagnosis
(2026-12-15) found NBA ATS picks in games lined 3.5-7 lost at 39.1%
(43-67-1), the entire season deficit. The Part A decomposition
(nba-band-leak-decomposition-2026-12-18.md) localized the leak under
the frozen interpretation rule to HOME picks in the band: 28-51
(35.4%, REAL), while away picks went 18-17-1 (51.4%). Cut 7 showed
the model overrates the home side it picks in the band by +6.94
points of margin on average (market: +3.67), so freeze resolution R2
indicates the FADE counterfactual for graduation.

Target (frozen): picks with 3.5 <= |line_spread| <= 7.0 and
pick_spread == 'home', on boards with gameday >= 2026-12-19 (the
first board generated after the freeze; the Dec 18 board predates it
and does not count).

Counterfactuals graded on every target pick:
    live    -- the published pick as-is
    fade    -- the opposite side at the published line (INDICATED;
               graduation is judged on fade only)
    no-play -- the pick withheld (gain = -(live net on target))

Graduation (frozen): readout at n >= 60 decided target picks; the
shadow wins only if fade is ahead of live by >= +0.5 winners/week
over the window (distinct ISO weeks with a graded shadow board).
Interim report at n = 30. Adoption is Bryant's separate call; this
watch changes nothing.

Grading uses grade_day.grade_pick verbatim; finals are the results
the live grading flow (nba-grade-day / nba-grade-night) has already
written into the season file -- identical scores, identical ATS
logic.

Modes:
    snapshot  log target picks from eligible season-log day entries
              not yet snapshotted (--dry-run prints what WOULD be
              logged and writes nothing; --date YYYY-MM-DD restricts
              to one board and is validation-only, dry-run implied)
    grade     grade logged picks whose finals are in the season
              file; rebuild grades.jsonl, summary.json, LEDGER.md
    all       both (default; what the nightly cron runs)
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

REPO = Path(__file__).resolve().parent.parent.parent
SITE_DATA = REPO / "site" / "data"
SEASON_PATH = SITE_DATA / "nba_season_2027.json"
SHADOW_DIR = REPO / "data" / "shadow" / "nba_band"
PT = ZoneInfo("America/Los_Angeles")

START_DATE = "2026-12-19"  # first board generated after the freeze (R7)
BAND_LO, BAND_HI = 3.5, 7.0
INDICATED = "fade"

sys.path.insert(0, str(REPO / "src" / "nba"))
from grade_day import grade_pick  # noqa: E402  (live grader, verbatim)


def is_target(p: dict) -> bool:
    return (p.get("pick_spread") == "home"
            and BAND_LO <= abs(p["line_spread"]) <= BAND_HI)


def board_rows(day_key: str, day: dict) -> list[dict]:
    """Target-pick ledger rows for one season-log day entry."""
    rows = []
    for p in day["picks"]:
        if not is_target(p):
            continue
        rows.append({
            "date": day_key,
            "home": p["home"],
            "away": p["away"],
            "line_spread": p["line_spread"],
            "line_total": p["line_total"],
            "our_spread": p["our_spread"],
            "spread_edge": p["spread_edge"],
            "pick_spread": p["pick_spread"],
            "pick_label": p["pick_spread_label"],
            "board_generated": day.get("generated"),
        })
    return rows


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


def snapshot(season_path: Path, shadow_dir: Path, dry_run: bool = False,
             only_date: str | None = None) -> list[dict]:
    season = json.loads(season_path.read_text())
    days = season["days"]
    existing = {(r["date"], r["home"], r["away"])
                for r in _read_jsonl(shadow_dir / "picks.jsonl")}
    new_rows: list[dict] = []
    for day_key in sorted(days):
        if only_date is not None:
            if day_key != only_date:
                continue
        elif day_key < START_DATE:
            continue
        for row in board_rows(day_key, days[day_key]):
            key = (row["date"], row["home"], row["away"])
            if key in existing:
                continue
            row["logged_at"] = datetime.now(PT).isoformat(timespec="seconds")
            new_rows.append(row)
            existing.add(key)
    if dry_run:
        for row in new_rows:
            print("WOULD LOG:", json.dumps(row))
        print(f"snapshot (dry-run): {len(new_rows)} target pick(s) "
              f"identified, nothing written")
        return new_rows
    if new_rows:
        shadow_dir.mkdir(parents=True, exist_ok=True)
        with (shadow_dir / "picks.jsonl").open("a") as f:
            for row in new_rows:
                f.write(json.dumps(row) + "\n")
    print(f"snapshot: logged {len(new_rows)} new target pick(s); "
          f"total logged: {len(existing)}")
    return new_rows


def load_finals(season_path: Path) -> dict[tuple[str, str, str], tuple[float, float]]:
    """Finals as written into the season file by the live grading flow."""
    season = json.loads(season_path.read_text())
    finals = {}
    for day_key, day in season["days"].items():
        for p in day["picks"]:
            r = p.get("result") or {}
            if "home_score" in r and "away_score" in r:
                finals[(day_key, p["home"], p["away"])] = (
                    r["home_score"], r["away_score"])
    return finals


def _tally(rows: list[dict], key: str) -> dict:
    w = sum(1 for r in rows if r[key] == "win")
    l = sum(1 for r in rows if r[key] == "loss")
    p = sum(1 for r in rows if r[key] == "push")
    return {"w": w, "l": l, "p": p, "net": w - l}


def grade_ledger(shadow_dir: Path, finals: dict) -> dict:
    picks = _read_jsonl(shadow_dir / "picks.jsonl")
    graded: list[dict] = []
    for row in picks:
        key = (row["date"], row["home"], row["away"])
        if key not in finals:
            continue
        hs, as_ = finals[key]
        live = grade_pick({"pick_spread": row["pick_spread"],
                           "line_spread": row["line_spread"],
                           "pick_total": None,
                           "line_total": row["line_total"]}, hs, as_)
        fade = grade_pick({"pick_spread":
                           "away" if row["pick_spread"] == "home" else "home",
                           "line_spread": row["line_spread"],
                           "pick_total": None,
                           "line_total": row["line_total"]}, hs, as_)
        graded.append({
            "date": row["date"], "home": row["home"], "away": row["away"],
            "home_score": hs, "away_score": as_,
            "live_ats": live["ats"], "fade_ats": fade["ats"],
        })
    decided = [g for g in graded if g["live_ats"] in ("win", "loss")]
    live_t = _tally(graded, "live_ats")
    fade_t = _tally(graded, "fade_ats")
    weeks = {date.fromisoformat(g["date"]).isocalendar()[:2] for g in graded}
    n_weeks = len(weeks)
    fade_gain = fade_t["net"] - live_t["net"]
    noplay_gain = -live_t["net"]
    summary = {
        "study": "NBA 3.5-7 band leak, Phase 2 #1 (home-pick target)",
        "prereg": "nba-band-leak-phase2-prereg-2026-12-18.md (FROZEN)",
        "indicated_counterfactual": INDICATED,
        "start_date": START_DATE,
        "logged": len(picks),
        "graded": len(graded),
        "decided": len(decided),
        "live": live_t,
        "fade": fade_t,
        "fade_gain_net": fade_gain,
        "noplay_gain_net": noplay_gain,
        "weeks_with_graded_boards": n_weeks,
        "fade_per_week": round(fade_gain / n_weeks, 3) if n_weeks else None,
        "noplay_per_week": round(noplay_gain / n_weeks, 3) if n_weeks else None,
        "graduation": {"n_bar": 60, "per_week_bar": 0.5,
                       "met": len(decided) >= 60 and n_weeks > 0
                       and (fade_gain / n_weeks) >= 0.5},
        "updated": datetime.now(PT).isoformat(timespec="seconds"),
    }
    # Milestones fire exactly once (persisted in summary.json).
    prev = {}
    spath = shadow_dir / "summary.json"
    if spath.exists():
        prev = json.loads(spath.read_text())
    for bar, name in ((30, "milestone_30"), (60, "milestone_60")):
        key = f"{name}_reached"
        if prev.get(key):
            summary[key] = prev[key]
        elif len(decided) >= bar:
            summary[key] = summary["updated"]
            print(f"{name.upper()}: decided target picks reached "
                  f"{len(decided)} (bar {bar})")
    shadow_dir.mkdir(parents=True, exist_ok=True)
    with (shadow_dir / "grades.jsonl").open("w") as f:
        for g in graded:
            f.write(json.dumps(g) + "\n")
    spath.write_text(json.dumps(summary, indent=1) + "\n")
    lines = [
        "# NBA band shadow ledger (Phase 2 #1)",
        "",
        "Target: band home picks (3.5 <= |line| <= 7, pick = home). "
        f"Indicated counterfactual: {INDICATED}. Bookkeeping only -- "
        "the live board is untouched.",
        "",
        f"- Logged: {summary['logged']}  Graded: {summary['graded']}  "
        f"Decided: {summary['decided']} (bar: 60)",
        f"- Live on target: {live_t['w']}-{live_t['l']}-{live_t['p']} "
        f"(net {live_t['net']:+d})",
        f"- Fade on target: {fade_t['w']}-{fade_t['l']}-{fade_t['p']} "
        f"(net {fade_t['net']:+d}) -- gain vs live "
        f"{fade_gain:+d} ({summary['fade_per_week']}/wk over "
        f"{n_weeks} week(s); bar +0.5/wk)",
        f"- No-play gain vs live: {noplay_gain:+d} "
        f"({summary['noplay_per_week']}/wk) -- recorded, not the "
        "graduation metric",
        "",
        "## Graded target picks",
        "",
    ]
    for g in graded:
        lines.append(f"- {g['date']}: {g['away']} @ {g['home']} "
                     f"{g['away_score']}-{g['home_score']} -- live "
                     f"{g['live_ats']}, fade {g['fade_ats']}")
    lines += ["", f"Updated: {summary['updated']}"]
    (shadow_dir / "LEDGER.md").write_text("\n".join(lines) + "\n")
    print(f"grade: {len(graded)} graded of {len(picks)} logged "
          f"({len(decided)} decided); live net {live_t['net']:+d}, "
          f"fade gain {fade_gain:+d} ({summary['fade_per_week']}/wk)")
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(
        description="NBA band shadow watch (bookkeeping only)")
    ap.add_argument("mode", nargs="?", default="all",
                    choices=("snapshot", "grade", "all"))
    ap.add_argument("--dry-run", action="store_true",
                    help="snapshot only: print what would be logged, "
                         "write nothing")
    ap.add_argument("--date", default=None,
                    help="snapshot one board date (validation only; "
                         "implies --dry-run)")
    ap.add_argument("--dir", default=None,
                    help="shadow dir override (validation runs only; "
                         "default data/shadow/nba_band)")
    args = ap.parse_args()
    shadow_dir = Path(args.dir) if args.dir else SHADOW_DIR
    if not shadow_dir.is_absolute():
        shadow_dir = REPO / shadow_dir
    dry = args.dry_run or args.date is not None
    if args.mode in ("snapshot", "all"):
        snapshot(SEASON_PATH, shadow_dir, dry_run=dry,
                 only_date=args.date)
    if args.mode in ("grade", "all") and not dry:
        grade_ledger(shadow_dir, load_finals(SEASON_PATH))


if __name__ == "__main__":
    main()
