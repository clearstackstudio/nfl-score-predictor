"""NCAAB team-logo paths for the Honest Line site.

Logos are downloaded from CBBD (cdn.collegefootballdata.com/cbb-logos)
into site/public/logos/ncaab/ by fetch_logos.py -- the same locally
hosted pattern CFB uses. The slug function must stay identical to the
one in site/app/lib/ncaab-team-logo.tsx and in fetch_logos.py:
lowercase, strip non-alphanumeric.

``logo_path`` returns the site path only when the file actually exists
on disk, so a team whose logo has not been fetched yet publishes a null
and the component falls back to its initials badge instead of a broken
image.
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
LOGO_DIR = REPO / "site" / "public" / "logos" / "ncaab"


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", name.lower())


def logo_path(name: str) -> str | None:
    s = slug(name)
    if s and (LOGO_DIR / f"{s}.png").exists():
        return f"/logos/ncaab/{s}.png"
    return None
