"use client";
import { useState } from "react";
import picksData from "../../data/ncaab_picks.json";
import seasonLog from "../../data/ncaab_season_2027.json";
import { fmtSpread, fmtPct, trim } from "../lib/format";
import NcaabTeamLogo from "../lib/ncaab-team-logo";
import Expandable from "../lib/expandable";
import AdSlot from "../lib/ad-slot";

type Pick = {
  away: string; home: string; away_abbr: string; home_abbr: string;
  away_logo?: string | null; home_logo?: string | null;
  gameday: string; weekday: string; neutral?: boolean;
  line_spread: number; line_total: number;
  our_spread: number; our_total: number;
  spread_edge: number; total_edge: number;
  pick_spread: "home" | "away" | null;
  pick_total: "over" | "under" | null;
  pick_spread_label: string | null;
  pick_total_label: string | null;
  pick_total_note?: string | null;
  spread_labels?: { home: string; away: string };
  cover_prob: number | null; ou_prob: number | null;
  win_prob?: number | null; top_confidence?: boolean;
  su_pick?: "home" | "away" | null; su_prob?: number | null;
  result?: { home_score: number; away_score: number; ats?: string; ou?: string; tier?: string; su?: string } | null;
};

type PicksFile = {
  sport: string; season: number; week?: number | null; date?: string | null;
  generated: string | null; disclaimer: string;
  preseason?: boolean; experimental?: boolean; experimental_note?: string | null;
  pending?: boolean; pending_reason?: string;
  parlay?: Parlay | null; picks: Pick[];
};

const data = picksData as PicksFile;

type DayLog = {
  date: string; generated: string | null;
  preseason?: boolean; experimental_note?: string | null;
  graded: boolean; complete: boolean;
  picks: Pick[]; parlay: Parlay;
};
type SeasonLog = { sport: string; season: number; days: Record<string, DayLog> };

type DayView = {
  date: string | null; season: number; generated: string | null;
  picks: Pick[]; parlay: Parlay; disclaimer: string;
  preseason?: boolean; experimental_note?: string | null;
  pending?: boolean; pending_reason?: string;
  isCurrent: boolean; complete: boolean;
};

const currentDay: DayView = {
  date: data.date ?? null,
  season: data.season,
  generated: data.generated,
  picks: data.picks,
  parlay: data.parlay ?? null,
  disclaimer: data.disclaimer,
  preseason: data.preseason ?? data.experimental,
  experimental_note: data.experimental_note,
  pending: data.pending,
  pending_reason: data.pending_reason,
  isCurrent: true,
  complete: false,
};

const pastDays: DayView[] = Object.entries((seasonLog as unknown as SeasonLog).days)
  .filter(([dk]) => dk !== data.date) // season log also holds the current day
  .map(([dk, d]) => ({
    date: d.date,
    season: (seasonLog as unknown as SeasonLog).season,
    generated: d.generated,
    picks: d.picks,
    parlay: d.parlay ?? null,
    disclaimer: "",
    preseason: d.preseason,
    experimental_note: d.experimental_note,
    isCurrent: false,
    complete: d.complete,
  }))
  .sort((a, b) => (b.date ?? "").localeCompare(a.date ?? ""));

const allDays: DayView[] = [currentDay, ...pastDays];

function fmtGameday(p: Pick): string {
  if (p.neutral) return "Neutral site";
  if (!p.gameday) return "";
  const parts = p.gameday.split("-").map(Number);
  if (parts.length < 3) return p.gameday;
  const [, m, d] = parts;
  const months = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  const wd = p.weekday ? p.weekday.slice(0, 3) + ", " : "";
  return `${wd}${months[m - 1]} ${d}`;
}

function fmtSlateDate(iso: string | null | undefined): string {
  if (!iso) return "";
  const parts = iso.split("-").map(Number);
  if (parts.length < 3) return iso;
  const [y, m, d] = parts;
  const months = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  const wd = new Date(Date.UTC(y, m - 1, d)).toLocaleDateString("en-US", { weekday: "short", timeZone: "UTC" });
  return `${wd}, ${months[m - 1]} ${d}`;
}

function spreadPickText(p: Pick): string {
  if (p.pick_spread_label) return `${p.pick_spread_label} · ${fmtPct(p.cover_prob)} to cover`;
  const team = p.pick_spread === "home" ? p.home : p.away;
  return `${team} · ${fmtPct(p.cover_prob)} to cover`;
}

function ouPickText(p: Pick): string {
  if (p.pick_total_label) return `${p.pick_total_label} · ${fmtPct(p.ou_prob)}`;
  return `${p.pick_total === "over" ? "Over" : "Under"} ${trim(p.line_total)} · ${fmtPct(p.ou_prob)}`;
}

function Eyebrow({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex items-center gap-3 text-xs font-semibold uppercase tracking-[0.18em] text-red-500/90 light:text-red-700">
      <span className="h-px w-8 bg-red-500/60 light:bg-red-600/70" aria-hidden="true" />
      {children}
    </div>
  );
}

function MarketPanel({
  name, ourLabel, ourCaption, vegasLabel, vegasCaption, edge, edgeCaption, pick,
}: {
  name: string; ourLabel: string; ourCaption: string;
  vegasLabel: string; vegasCaption: string;
  edge: number; edgeCaption: string; pick: React.ReactNode;
}) {
  return (
    <div className="mt-4 overflow-hidden rounded-xl border border-white/5 bg-zinc-950/70 light:border-zinc-200 light:bg-zinc-50">
      <div className="grid grid-cols-3 divide-x divide-white/5 light:divide-zinc-200">
        <div className="p-3.5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">{name} · us</div>
          <div className="tnum mt-1.5 font-mono text-[15px] font-semibold text-zinc-100 light:text-zinc-900">{ourLabel}</div>
          <div className="mt-0.5 text-[11px] text-zinc-600 light:text-zinc-500">{ourCaption}</div>
        </div>
        <div className="p-3.5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">{name} · Vegas</div>
          <div className="tnum mt-1.5 font-mono text-[15px] text-zinc-400 light:text-zinc-600">{vegasLabel}</div>
          <div className="mt-0.5 text-[11px] text-zinc-600 light:text-zinc-500">{vegasCaption}</div>
        </div>
        <div className="p-3.5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">Disagreement</div>
          <div className="tnum mt-1.5 font-mono text-[15px] text-zinc-400 light:text-zinc-600">{trim(Math.abs(edge))} pts</div>
          <div className="mt-0.5 text-[11px] text-zinc-600 light:text-zinc-500">{edgeCaption}</div>
        </div>
      </div>
      <div className="border-t border-white/5 light:border-zinc-200">{pick}</div>
    </div>
  );
}

function PickStrip({ active, note, children }: { active: boolean; note?: string | null; children: React.ReactNode }) {
  if (active) {
    return (
      <div className="border-l-2 border-red-500 bg-red-500/[0.07] px-4 py-3">
        <div className="text-[10px] font-bold uppercase tracking-[0.16em] text-red-500/90 light:text-red-700">Model pick</div>
        <div className="mt-0.5 text-[15px] font-semibold text-red-100 light:text-red-800">{children}</div>
      </div>
    );
  }
  if (note) {
    return <div className="px-4 py-2.5 text-[13px] text-zinc-500 light:text-zinc-500">{note}</div>;
  }
  return <div className="px-4 py-2.5 text-[13px] text-zinc-600 light:text-zinc-500">No play — we agree with Vegas here.</div>;
}

function SuStrip({ p }: { p: Pick }) {
  // Straight-up pick (2027-01-01): the model favorite in every game.
  // Boards generated with su_pick render the stored fields; boards
  // published earlier carry the same information as win_prob (P(home
  // wins)), so the favorite is derived from it verbatim -- no new math.
  const side = p.su_pick ?? (p.win_prob != null ? (p.win_prob >= 0.5 ? "home" : "away") : null);
  const prob = p.su_prob ?? (p.win_prob != null ? Math.max(p.win_prob, 1 - p.win_prob) : null);
  if (!side || prob == null) return null;
  const team = side === "home" ? p.home : p.away;
  const r = p.result?.su;
  return (
    <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-white/5 bg-zinc-950/70 px-4 py-2.5 light:border-zinc-200 light:bg-zinc-50">
      <span className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">Straight-up pick</span>
      <span className="flex items-center gap-2 text-sm font-semibold text-zinc-200 light:text-zinc-800">
        {team} · {fmtPct(prob)} to win outright
        {r && (
          <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${
            r === "win"
              ? "bg-emerald-400/15 text-emerald-300 light:bg-emerald-600/10 light:text-emerald-700"
              : "bg-rose-400/15 text-rose-300 light:bg-rose-600/10 light:text-rose-700"
          }`}>
            {r === "win" ? "✓ Won" : "✗ Lost"}
          </span>
        )}
      </span>
    </div>
  );
}

function GameCard({ p }: { p: Pick }) {
  return (
    <article className="rounded-2xl border border-white/10 bg-gradient-to-b from-zinc-900/70 to-zinc-900/30 p-5 transition-colors hover:border-white/20 light:border-zinc-200 light:from-white light:to-zinc-50 light:hover:border-zinc-300">
      <Expandable>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex flex-wrap items-center gap-x-2.5 text-[17px] font-bold tracking-tight">
          <span className="inline-flex items-center gap-2">
            <NcaabTeamLogo abbr={p.away_abbr} name={p.away} logo={p.away_logo} size={26} />{p.away}
          </span>
          <span className="text-sm font-medium text-zinc-600 light:text-zinc-400">{p.neutral ? "vs" : "@"}</span>
          <span className="inline-flex items-center gap-2">
            <NcaabTeamLogo abbr={p.home_abbr} name={p.home} logo={p.home_logo} size={26} />{p.home}
          </span>
        </h2>
        <span className="rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-xs font-medium text-zinc-400 light:border-zinc-200 light:bg-zinc-100 light:text-zinc-600">
          {fmtGameday(p)}
        </span>
      </div>
      <MarketPanel
        name="Spread"
        ourLabel={fmtSpread(p.our_spread, p.home_abbr, p.away_abbr)}
        ourCaption="Our number"
        vegasLabel={fmtSpread(p.line_spread, p.home_abbr, p.away_abbr)}
        vegasCaption="Vegas line"
        edge={p.spread_edge}
        edgeCaption="pts of disagreement"
        pick={<PickStrip active={!!p.pick_spread}>{p.pick_spread ? spreadPickText(p) : null}</PickStrip>}
      />
      <SuStrip p={p} />
      <MarketPanel
        name="Total"
        ourLabel={trim(p.our_total)}
        ourCaption="Our number"
        vegasLabel={trim(p.line_total)}
        vegasCaption="Vegas line"
        edge={p.total_edge}
        edgeCaption="pts of disagreement"
        pick={<PickStrip active={!!p.pick_total} note={p.pick_total_note}>{p.pick_total ? ouPickText(p) : null}</PickStrip>}
      />
      </Expandable>
    </article>
  );
}

type ParlayLeg = { game: string; market: "spread" | "total" | "moneyline"; label: string; prob: number };
type Parlay = { legs: ParlayLeg[]; combined_prob: number; fair_odds: string; book_pays?: string } | null;

function ParlayCard({ parlay, title }: { parlay: Parlay; title: string }) {
  if (!parlay || parlay.legs.length < 2) return null;
  return (
    <section className="mb-8 overflow-hidden rounded-2xl border border-red-500/25 bg-gradient-to-b from-red-500/[0.09] to-red-500/[0.03]">
      <div className="flex flex-wrap items-baseline justify-between gap-2 px-5 pt-5">
        <div>
          <div className="text-[11px] font-bold uppercase tracking-[0.18em] text-red-500/90 light:text-red-700">For fun · not a strategy</div>
          <h2 className="mt-1 font-display text-3xl font-semibold uppercase tracking-wide">{title}</h2>
        </div>
        <span className="text-sm text-zinc-500">Our top-confidence favorites to win outright, combined</span>
      </div>
      <ul className="mt-4 space-y-2 px-5">
        {parlay.legs.map((l) => (
          <li key={`${l.game}-${l.market}`} className="flex items-center justify-between gap-3 rounded-xl border border-white/5 bg-zinc-950/70 px-4 py-2.5 light:border-zinc-200 light:bg-white">
            <div>
              <span className="font-bold text-red-200 light:text-red-700">{l.label}</span>
              <span className="ml-2 text-sm text-zinc-500">{l.game}</span>
            </div>
            <span className="tnum font-mono text-sm font-semibold text-zinc-300 light:text-zinc-700">{fmtPct(l.prob)}</span>
          </li>
        ))}
      </ul>
      <div className={`mt-4 grid gap-3 px-5 ${parlay.book_pays ? "grid-cols-2" : "grid-cols-1"}`}>
        <div className="rounded-xl border border-white/5 bg-zinc-950/70 p-3.5 light:border-zinc-200 light:bg-white">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">Model&rsquo;s combined chance</div>
          <div className="tnum mt-1 text-xl font-extrabold">{fmtPct(parlay.combined_prob)} <span className="text-sm font-semibold text-zinc-400 light:text-zinc-600">· fair odds {parlay.fair_odds}</span></div>
        </div>
        {parlay.book_pays && (
          <div className="rounded-xl border border-white/5 bg-zinc-950/70 p-3.5 light:border-zinc-200 light:bg-white">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">Books pay</div>
            <div className="tnum mt-1 text-xl font-extrabold">{parlay.book_pays} <span className="text-sm font-semibold text-zinc-400 light:text-zinc-600">on {parlay.legs.length} legs, at today&rsquo;s moneyline prices</span></div>
          </div>
        )}
      </div>
      <p className="px-5 pb-5 pt-4 text-[13px] leading-relaxed text-zinc-400 light:text-zinc-600">
        Every leg is a Top-Confidence favorite — a team the model gives at least a 90% chance to win
        outright — so the payout is short: the market prices these games the same way. Parlays still
        multiply the book&rsquo;s edge along with the payout. Entertainment, not a strategy.
      </p>
    </section>
  );
}

function tierFav(p: Pick) {
  const homeFav = p.our_spread > 0;
  const wp = p.win_prob ?? 0;
  return {
    team: homeFav ? p.home : p.away,
    abbr: homeFav ? p.home_abbr : p.away_abbr,
    opp: homeFav ? p.away : p.home,
    prob: homeFav ? wp : 1 - wp,
    line: p.spread_labels ? p.spread_labels[homeFav ? "home" : "away"] : null,
  };
}

function TopConfidenceTier({ day, days }: { day: DayView; days: DayView[] }) {
  const tier = day.picks
    .filter((p) => p.top_confidence)
    .sort((a, b) => tierFav(b).prob - tierFav(a).prob);
  if (tier.length === 0) return null;
  let w = 0, l = 0;
  for (const d of days)
    for (const p of d.picks) {
      if (p.result?.tier === "win") w++;
      else if (p.result?.tier === "loss") l++;
    }
  const recordLine =
    w + l > 0
      ? `Tier record this season: ${w}–${l} · ${fmtPct(winPct(w, l))} straight-up`
      : "Tier record this season: 0–0 — the first tier results grade tomorrow morning.";
  return (
    <section className="mb-8 overflow-hidden rounded-2xl border border-emerald-500/25 bg-gradient-to-b from-emerald-500/[0.09] to-emerald-500/[0.03] light:from-emerald-50 light:to-emerald-50/50">
      <div className="flex flex-wrap items-baseline justify-between gap-2 px-5 pt-5">
        <div>
          <div className="text-[11px] font-bold uppercase tracking-[0.18em] text-emerald-500/90 light:text-emerald-700">
            Straight-up winners only · not against the spread
          </div>
          <h2 className="mt-1 font-display text-3xl font-semibold uppercase tracking-wide">
            Top-Confidence Winners
          </h2>
        </div>
        <span className="tnum text-sm font-semibold text-zinc-300 light:text-zinc-700">{recordLine}</span>
      </div>
      <p className="mt-3 max-w-3xl px-5 text-[13px] leading-relaxed text-zinc-400 light:text-zinc-600">
        Every game below is one where the model gives the favorite at least a 90% chance to win the
        game <strong className="text-zinc-200 light:text-zinc-800">outright</strong>. These are{" "}
        <strong className="text-zinc-200 light:text-zinc-800">not spread picks</strong> — in several
        of them our spread pick above is actually the underdog, because the model expects the
        favorite to win without covering a huge number. Why publish it: in walk-forward,
        out-of-sample testing (our Dec 15 calibration study), this tier won{" "}
        <strong className="text-zinc-200 light:text-zinc-800">98.2% of its games (56–1)</strong>.
        The honest context: these are mismatch games — the market names the same winner almost
        every time, and the moneyline price already charges for the certainty. This is winner
        identification, not a betting edge.
      </p>
      <ul className="mt-4 space-y-2 px-5 pb-5">
        {tier.map((p) => {
          const f = tierFav(p);
          const r = p.result;
          return (
            <li
              key={`${p.away}-${p.home}`}
              className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/5 bg-zinc-950/70 px-4 py-2.5 light:border-zinc-200 light:bg-white"
            >
              <div className="flex items-center gap-2">
                <NcaabTeamLogo abbr={f.abbr} name={f.team} size={22} />
                <span className="font-bold text-emerald-200 light:text-emerald-800">{f.team}</span>
                <span className="text-sm text-zinc-500">over {f.opp}</span>
                {r?.tier && (
                  <span
                    className={`rounded-full border px-2 py-0.5 text-[11px] font-bold uppercase tracking-wider ${
                      r.tier === "win"
                        ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-400 light:text-emerald-700"
                        : "border-red-500/30 bg-red-500/10 text-red-400 light:text-red-700"
                    }`}
                  >
                    {r.tier === "win" ? `Won ${trim(r.away_score)}–${trim(r.home_score)}` : `Lost ${trim(r.away_score)}–${trim(r.home_score)}`}
                  </span>
                )}
              </div>
              <div className="flex items-baseline gap-3">
                {f.line && <span className="text-xs text-zinc-500">Market: {f.line}</span>}
                <span className="tnum font-mono text-sm font-semibold text-zinc-300 light:text-zinc-700">
                  {(f.prob * 100).toFixed(1)}% to win
                </span>
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function PendingNotice({ reason }: { reason?: string }) {
  return (
    <div className="rounded-2xl border border-red-500/25 bg-red-500/[0.06] p-8 text-center light:bg-red-50">
      <div className="font-display text-2xl font-semibold uppercase tracking-wide">No card yet</div>
      <p className="mx-auto mt-3 max-w-xl text-[15px] leading-relaxed text-zinc-400 light:text-zinc-600">
        {reason ?? "No games on today's slate yet."} Check back soon — the pipeline, the model, and the backtest are all built.
        Only the data connection is missing.
      </p>
    </div>
  );
}

function winPct(w: number, l: number): number | null {
  return w + l === 0 ? null : w / (w + l);
}

function SeasonRecord({ days, href }: { days: DayView[]; href: string }) {
  let aw = 0, al = 0, ap = 0, ow = 0, ol = 0, op = 0;
  let sw = 0, sl = 0;
  for (const d of days)
    for (const p of d.picks) {
      const r = p.result;
      if (r?.ats === "win") aw++; else if (r?.ats === "loss") al++; else if (r?.ats === "push") ap++;
      if (r?.ou === "win") ow++; else if (r?.ou === "loss") ol++; else if (r?.ou === "push") op++;
      if (r?.su === "win") sw++; else if (r?.su === "loss") sl++;
    }
  if (aw + al + ow + ol === 0) return null;
  // Published straight-up record: only games graded with an su result
  // (boards published with SU picks, from Jan 2027 forward) count. The
  // card appears once the first SU result grades -- never backfilled.
  // (The Top-Confidence tier above is a separate, narrower record.)
  const hasSu = sw + sl > 0;
  const card = "rounded-xl border border-white/10 bg-zinc-900/50 p-4 transition-colors hover:border-red-500/40 light:border-zinc-200 light:bg-white";
  return (
    <a href={href} className={`mb-8 grid max-w-2xl gap-3 ${hasSu ? "grid-cols-3" : "grid-cols-2"}`} aria-label="Season record — full track record">
      <div className={card}>
        <div className="tnum text-xl font-extrabold">
          {aw}-{al}-{ap}
          <span className="ml-2 text-sm font-semibold text-zinc-400 light:text-zinc-600">{fmtPct(winPct(aw, al))}</span>
        </div>
        <div className="mt-1 text-xs text-zinc-500">ATS this season →</div>
      </div>
      <div className={card}>
        <div className="tnum text-xl font-extrabold">
          {ow}-{ol}-{op}
          <span className="ml-2 text-sm font-semibold text-zinc-400 light:text-zinc-600">{fmtPct(winPct(ow, ol))}</span>
        </div>
        <div className="mt-1 text-xs text-zinc-500">O/U this season →</div>
      </div>
      {hasSu && (
        <div className={card}>
          <div className="tnum text-xl font-extrabold">
            {sw}-{sl}
            <span className="ml-2 text-sm font-semibold text-zinc-400 light:text-zinc-600">{fmtPct(winPct(sw, sl))}</span>
          </div>
          <div className="mt-1 text-xs text-zinc-500">Straight-up picks · since Jan 2027 →</div>
        </div>
      )}
    </a>
  );
}

export default function NcaabHome() {
  const [sel, setSel] = useState(0);
  const dv = allDays[sel] ?? currentDay;
  const picks = dv.picks;
  const isPending = !!dv.pending || picks.length === 0;
  const nSpread = picks.filter((p) => p.pick_spread).length;
  const nTotal = picks.filter((p) => p.pick_total).length;
  const seasonLabel = `${dv.season - 1}–${String(dv.season).slice(2)}`;
  const showPreseason = dv.preseason === true || !!dv.experimental_note;

  return (
    <div>
      <AdSlot format="leaderboard" league="ncaab" />
      <div className="mb-8">
        <Eyebrow>
          NCAAB · {seasonLabel} season
          {dv.date ? ` · ${fmtSlateDate(dv.date)}` : ""}
          {dv.generated ? ` · generated ${dv.generated}` : ""}
          {!dv.isCurrent && !dv.complete && (
            <span className="ml-2 rounded bg-zinc-500/15 px-2 py-0.5 text-zinc-400 light:text-zinc-600">partial</span>
          )}
        </Eyebrow>
        <h1 className="mt-3 font-display text-5xl font-semibold uppercase leading-[0.95] tracking-wide sm:text-6xl">
          {dv.isCurrent ? (
            <>NCAAB <span className="text-red-500 light:text-red-600">picks</span></>
          ) : (
            <><span className="text-red-500 light:text-red-600">{fmtSlateDate(dv.date)}</span> slate</>
          )}
        </h1>
        {allDays.length > 1 && (
          <div className="mt-4 flex flex-wrap gap-2" role="tablist" aria-label="Browse days">
            {allDays.map((d, i) => (
              <button
                key={d.date ?? "current"}
                role="tab"
                aria-selected={i === sel}
                onClick={() => setSel(i)}
                className={`rounded-full border px-3.5 py-1.5 text-sm font-semibold transition ${
                  i === sel
                    ? "border-red-500 bg-red-500/15 text-red-200 light:border-red-600 light:bg-red-600/10 light:text-red-700"
                    : "border-zinc-800 bg-zinc-900 text-zinc-400 hover:border-zinc-600 hover:text-zinc-200 light:border-zinc-200 light:bg-white light:text-zinc-600 light:hover:border-zinc-400"
                }`}
              >
                {d.isCurrent ? `${fmtSlateDate(d.date)} · today` : fmtSlateDate(d.date)}
              </button>
            ))}
          </div>
        )}
        <p className="mt-4 max-w-2xl text-[15px] leading-relaxed text-zinc-400 light:text-zinc-600">
          Tonight&rsquo;s slate from adjusted per-possession efficiency ratings — opponent-adjusted
          offensive/defensive points per possession plus tempo, EMA-weighted with a fitted home
          edge of 5.04 points, and November updates down-weighted for transfer-portal roster
          noise. The model never sees the betting line; the line is only the benchmark we
          measure against. Same honesty rules as every sport here: every pick published
          before tip-off, every result graded in public.
        </p>
        <p className="mt-3 max-w-2xl text-[13px] leading-relaxed text-zinc-500 light:text-zinc-600">
          Exhibition games (before the Nov 1 regular-season opener) are excluded from training
          and from the graded record — if one ever lands on a card, it&rsquo;s flagged experimental,
          same as the NBA preseason policy.
        </p>
        {showPreseason && (
          <div className="mt-5 max-w-2xl rounded-xl border border-sky-400/30 bg-sky-400/10 px-4 py-3 light:bg-sky-50">
            <div className="text-xs font-bold uppercase tracking-[0.16em] text-sky-300 light:text-sky-700">Preseason — experimental</div>
            <p className="mt-1 text-sm leading-relaxed text-sky-200/90 light:text-sky-800">
              {dv.experimental_note ?? "The model is running before it has seen a real regular-season game. Treat these numbers as a calibration exercise, not as picks."}
            </p>
          </div>
        )}
        {isPending ? (
          <div className="mt-6"><PendingNotice reason={dv.pending_reason} /></div>
        ) : (
          <>
            <div className="mt-5 flex flex-wrap gap-x-8 gap-y-3">
              {[[String(picks.length), "games"], [String(nSpread), "spread plays"], [String(nTotal), "total plays"]].map(([v, l]) => (
                <div key={l} className="flex items-baseline gap-2">
                  <span className="tnum font-display text-3xl font-semibold text-zinc-100 light:text-zinc-900">{v}</span>
                  <span className="text-xs font-medium uppercase tracking-wider text-zinc-500">{l}</span>
                </div>
              ))}
            </div>
            <p className="mt-5 max-w-2xl rounded-xl border border-red-500/25 bg-red-500/10 px-4 py-3 text-sm leading-relaxed text-red-200/90 light:text-red-800">
              {dv.isCurrent ? dv.disclaimer : "Graded results — every pick marked won, lost, or push. Nothing hidden, nothing rewritten."}
            </p>
          </>
        )}
      </div>

      {!isPending && <SeasonRecord days={allDays} href="/ncaab/track-record" />}

      {!isPending && <TopConfidenceTier day={dv} days={allDays} />}

      {!isPending && <ParlayCard parlay={dv.parlay ?? null} title="Parlay of the night" />}

      <AdSlot format="rectangle" league="ncaab" />

      {!isPending && picks.length > 0 && (
        <>
          <div className="mb-4 flex items-baseline justify-between">
            <h2 className="font-display text-2xl font-semibold uppercase tracking-wide">Every game</h2>
            <span className="text-sm text-zinc-500">Model vs. Vegas, side by side</span>
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            {picks.map((p) => <GameCard key={`${p.away}-${p.home}`} p={p} />)}
          </div>
        </>
      )}
    </div>
  );
}
