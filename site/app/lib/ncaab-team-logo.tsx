"use client";

import { useState } from "react";

function slug(name: string): string {
  return name.toLowerCase().replace(/[^a-z0-9]+/g, "");
}

function initials(name: string): string {
  const words = name.replace(/^(The) /i, "").split(/\s+/);
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
  return (words[0][0] + words[words.length - 1][0]).toUpperCase();
}

/** NCAAB team badge: real logo from /logos/ncaab/<slug>.png (downloaded
 *  from CBBD by src/ncaab/fetch_logos.py, hosted locally like CFB's),
 *  falling back to an initials badge if the logo is missing or fails to
 *  load. An explicit `logo` path from the picks data wins when present;
 *  otherwise the path is derived from the canonical CBBD team name.
 *  Slug must stay identical to src/ncaab/logos.py. */
export default function NcaabTeamLogo({
  abbr,
  name,
  logo,
  size = 26,
}: {
  abbr: string;
  name?: string;
  logo?: string | null;
  size?: number;
}) {
  const [failed, setFailed] = useState(false);
  const label = name ?? abbr;
  if (failed) {
    return (
      <span
        aria-hidden="true"
        title={label}
        className="inline-flex shrink-0 items-center justify-center rounded-full bg-red-500/15 font-display text-[11px] font-bold text-red-300 light:bg-red-600/15 light:text-red-700"
        style={{ width: size, height: size }}
      >
        {initials(label)}
      </span>
    );
  }
  return (
    <img
      src={logo ?? `/logos/ncaab/${slug(label)}.png`}
      alt={`${label} logo`}
      width={size}
      height={size}
      className="inline-block shrink-0"
      loading="lazy"
      onError={() => setFailed(true)}
    />
  );
}
