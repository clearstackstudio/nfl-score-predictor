"""One-time backfill: freeze top-confidence tier fields onto a board
that was generated before daily_picks.py carried them.

The tier fields are a deterministic function of the board's OWN
published our_spread (see top_confidence.py), so backfilling a board
that is already live adds exactly the fields generation would have
written -- nothing else on the board changes. Only the CURRENT board
date is touched, and only while its season-log day is still ungraded.

Usage:
    TZ=America/Los_Angeles .venv-cfb/bin/python \
        src/ncaab/backfill_top_confidence.py [--date YYYY-MM-DD]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from top_confidence import tier_fields

REPO = Path(__file__).resolve().parent.parent.parent
SITE_DATA = REPO / "site" / "data"


def add_fields(picks: list[dict]) -> int:
    n = 0
    for p in picks:
        if "win_prob" in p and "top_confidence" in p:
            continue
        p.update(tier_fields(p["our_spread"]))
        n += 1
    return n


def main() -> None:
    ap = argparse.ArgumentParser(description="Backfill tier fields")
    ap.add_argument("--date", default=None,
                    help="board date (default: current board's date)")
    args = ap.parse_args()

    board_path = SITE_DATA / "ncaab_picks.json"
    board = json.loads(board_path.read_text())
    day_key = args.date or board["date"]
    if board["date"] != day_key:
        print(f"board is for {board['date']}, not {day_key}; refusing")
        sys.exit(1)

    season = board["season"]
    log_path = SITE_DATA / f"ncaab_season_{season}.json"
    log = json.loads(log_path.read_text())
    day = log["days"].get(day_key)
    if day is None:
        print(f"no season-log day {day_key}; refusing")
        sys.exit(1)
    if day.get("graded"):
        print(f"day {day_key} already graded; refusing to touch it")
        sys.exit(1)

    bp, lp = board["picks"], day["picks"]
    assert len(bp) == len(lp), "board/log pick counts differ"
    for a, b in zip(bp, lp):
        assert (a["home"], a["away"], a["our_spread"]) == \
               (b["home"], b["away"], b["our_spread"]), \
            f"board/log mismatch: {a['away']} @ {a['home']}"

    n_board = add_fields(bp)
    n_log = add_fields(lp)
    board_path.write_text(json.dumps(board, indent=2))
    log_path.write_text(json.dumps(log, indent=2))
    tier = [p for p in bp if p["top_confidence"]]
    print(f"{day_key}: added tier fields to {n_board} board picks and "
          f"{n_log} season-log picks; {len(tier)} in the tier:")
    for p in tier:
        fav = p["home"] if p["our_spread"] > 0 else p["away"]
        prob = max(p["win_prob"], 1.0 - p["win_prob"])
        print(f"  {prob:.1%}  {fav} over "
              f"{p['away'] if fav == p['home'] else p['home']}")


if __name__ == "__main__":
    main()
