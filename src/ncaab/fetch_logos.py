"""Download D-I team logos from CBBD into site/public/logos/ncaab/.

Mirrors cfb/fetch_cfb_logos.py: CBBD's /teams response carries logo
URLs on cdn.collegefootballdata.com (cbb-logos/<size>/<sourceId>.png);
we host the 256px light variant locally so the site never hotlinks.

Slug function must stay identical to the one in
site/app/lib/ncaab-team-logo.tsx and src/ncaab/logos.py: lowercase,
strip non-alphanumeric. Idempotent: existing non-empty files are
skipped, so nightly/occasional re-runs only fetch new teams.

Run: .venv-cfb/bin/python src/ncaab/fetch_logos.py [--season 2027]
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_data import client  # noqa: E402
from logos import LOGO_DIR, slug  # noqa: E402

import cbbd  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=2027,
                    help="CBBD season (ending year); 2027 = 2026-27")
    args = ap.parse_args()

    teams = cbbd.TeamsApi(client()).get_teams(season=args.season)
    print(f"{len(teams)} teams for season {args.season}")

    LOGO_DIR.mkdir(parents=True, exist_ok=True)
    seen: dict[str, str] = {}
    ok = fail = skipped = 0
    for t in teams:
        d = t.to_dict()
        school = d.get("school") or ""
        s = slug(school)
        if not s:
            print(f"  SKIP (empty slug): {school!r}")
            skipped += 1
            continue
        if s in seen:
            print(f"  COLLISION: {school!r} -> {s} (already {seen[s]!r})")
            fail += 1
            continue
        seen[s] = school
        dest = LOGO_DIR / f"{s}.png"
        if dest.exists() and dest.stat().st_size > 0:
            skipped += 1
            continue
        logos = d.get("logos") or []
        # Prefer the 256px light logo, exactly as the CFB fetcher does.
        url = next((u for u in logos if "/256/" in u and "dark" not in u),
                   logos[0] if logos else None)
        if not url:
            print(f"  NO LOGO URL: {school}")
            fail += 1
            continue
        try:
            # curl handles the CDN's connection resets far better than
            # urllib here; retry through them with backoff.
            r = subprocess.run(
                ["curl", "-sS", "--retry", "5", "--retry-all-errors",
                 "--retry-delay", "2", "--max-time", "60",
                 "-A", "honest-line/1.0", "-o", str(dest), url],
                capture_output=True, text=True, timeout=120)
            if r.returncode != 0:
                raise RuntimeError(r.stderr.strip()[-200:])
            if dest.stat().st_size < 500:
                dest.unlink(missing_ok=True)
                raise ValueError(f"suspiciously small ({dest.stat().st_size} bytes)")
            ok += 1
            time.sleep(0.4)
        except Exception as e:
            print(f"  FAIL {school}: {e}")
            fail += 1
    print(f"downloaded={ok} already_had={skipped} failed={fail}")


if __name__ == "__main__":
    main()
