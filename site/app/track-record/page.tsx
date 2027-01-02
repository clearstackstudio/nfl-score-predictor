import type { Metadata } from "next";
import record from "../../data/track_record.json";
import seasonLog from "../../data/season_2026.json";
import { fmtPct, fmtSpread, trim } from "../lib/format";
import CollapsibleGroup from "../lib/collapsible-group";

export const metadata: Metadata = {
  title: "NFL track record",
  description:
    "The complete Honest Line NFL track record: every pick graded against the spread and totals, season by season, in public.",
  alternates: { canonical: "/track-record" },
};

type Season = {
  season: number; games: number; straight_up_pct: number;
  our_rmse: number; line_rmse: number;
  ats_w: number; ats_l: number; ats_p: number; ats_pct: number | null;
};

type GradedPick = {
  away_abbr: string; home_abbr: string;
  line_spread: number; line_total: number;
  our_spread: number; our_total: number;
  pick_spread: "home" | "away" | null;
  pick_total: "over" | "under" | null;
  pick_spread_label: string | null;
  pick_total_label: string | null;
  cover_prob: number | null; ou_prob: number | null; win_prob?: number | null;
  su_pick?: "home" | "away" | null; su_prob?: number | null;
  result: {
    home_score: number; away_score: number;
    ats?: "win" | "loss" | "push"; ou?: "win" | "loss" | "push";
    su?: "win" | "loss" | "push";
  } | null;
};

type ParlayLeg = { game: string; market: string; label: string; prob: number };
type WeekLog = {
  generated: string; complete: boolean; picks: GradedPick[];
  parlay: { legs: ParlayLeg[]; result: "win" | "loss" | "push" | null } | null;
};

type SeasonLog = { season: number; weeks: Record<string, WeekLog> };

const seasons = record.seasons as Season[];

function decadeOf(s: Season) {
  return Math.floor(s.season / 10) * 10;
}

export default function TrackRecord() {
  const totalGames = seasons.reduce((a, s) => a + s.games, 0);
  const tw = seasons.reduce((a, s) => a + s.ats_w, 0);
  const tl = seasons.reduce((a, s) => a + s.ats_l, 0);
  const tp = seasons.reduce((a, s) => a + s.ats_p, 0);
  const su = seasons.reduce((a, s) => a + s.straight_up_pct * s.games, 0) / totalGames;

  const decades = new Map<number, Season[]>();
  for (const s of seasons) {
    const d = decadeOf(s);
    if (!decades.has(d)) decades.set(d, []);
    decades.get(d)!.push(s);
  }

  return (
    <div>
      <div className="flex items-center gap-3 text-xs font-semibold uppercase tracking-[0.18em] text-red-500/90 light:text-red-700">
        <span className="h-px w-8 bg-red-500/60 light:bg-red-600/70" aria-hidden="true" />
        Full history · nothing hidden
      </div>
      <h1 className="mt-3 font-display text-5xl font-semibold uppercase leading-[0.95] tracking-wide">
        Track <span className="text-red-500 light:text-red-600">record</span>
      </h1>
      <p className="mt-4 max-w-2xl text-sm text-zinc-400 light:text-zinc-600">{record.model}</p>

      <LiveSeason log={seasonLog as unknown as SeasonLog} />

      <h2 className="mt-12 font-display text-3xl font-semibold uppercase tracking-wide">Historical backtest</h2>
      <p className="mt-1 max-w-2xl text-[15px] leading-relaxed text-zinc-400 light:text-zinc-600">
        45 seasons of walk-forward predictions from our earlier Elo model — the predecessor to today&apos;s EPA ratings — graded against actual final scores.
      </p>

      <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-4">
        {[
          { label: "Seasons backtested", value: String(seasons.length) },
          { label: "Games", value: totalGames.toLocaleString() },
          { label: "Straight-up · all games", value: fmtPct(su) },
          { label: "ATS (≥1.5pt edge)", value: `${tw}-${tl}-${tp} · ${fmtPct(tw / (tw + tl))}` },
        ].map((c) => (
          <div key={c.label} className="rounded-xl border border-white/10 bg-zinc-900/50 p-4 light:border-zinc-200 light:bg-white">
            <div className="tnum text-2xl font-extrabold">{c.value}</div>
            <div className="mt-1 text-xs text-zinc-500">{c.label}</div>
          </div>
        ))}
      </div>

      <h2 className="mt-12 font-display text-3xl font-semibold uppercase tracking-wide">ATS by decade — the edge decays</h2>
      <p className="mt-1 max-w-2xl text-[15px] leading-relaxed text-zinc-400 light:text-zinc-600">
        The model beats bad lines from weak eras. Against the modern market, it does not.
        The dashed line is 52.4% — break-even against standard -110 vig.
      </p>

      {/* Visual: decade win % vs break-even */}
      <div className="mt-4 space-y-3 rounded-2xl border border-zinc-800 bg-zinc-900/40 p-5 light:border-zinc-200 light:bg-zinc-50">
        {[...decades.entries()].map(([d, ss]) => {
          const w = ss.reduce((a, s) => a + s.ats_w, 0);
          const l = ss.reduce((a, s) => a + s.ats_l, 0);
          const pct = w / (w + l);
          // scale 45%..60% across the bar
          const left = Math.max(0, Math.min(100, ((pct - 0.45) / 0.15) * 100));
          const be = ((0.524 - 0.45) / 0.15) * 100;
          const good = pct >= 0.524;
          return (
            <div key={d} className="flex items-center gap-3">
              <div className="w-12 shrink-0 text-sm font-bold">{d}s</div>
              <div className="relative h-6 flex-1 rounded bg-zinc-800/70 light:bg-zinc-200">
                <div
                  className="absolute inset-y-0 left-0 w-px bg-zinc-500 light:bg-zinc-400"
                  style={{ left: `${be}%` }}
                  title="Break-even 52.4%"
                />
                <div
                  className={`absolute inset-y-1 rounded ${good ? "bg-emerald-400/80 light:bg-emerald-500" : "bg-red-400/80 light:bg-red-500"}`}
                  style={{ width: `${left}%` }}
                />
              </div>
              <div className={`w-16 shrink-0 text-right font-mono text-sm font-bold ${good ? "text-emerald-400 light:text-emerald-700" : "text-red-400 light:text-red-600"}`}>
                {fmtPct(pct)}
              </div>
            </div>
          );
        })}
      </div>

      <div className="mt-4 overflow-x-auto rounded-xl border border-zinc-800 light:border-zinc-200">
        <table className="w-full min-w-[560px] text-sm">
          <thead className="sticky-head">
            <tr className="bg-zinc-900 text-left text-xs uppercase tracking-wider text-zinc-400 light:bg-zinc-100 light:text-zinc-600">
              <th className="px-4 py-3">Decade</th>
              <th className="px-4 py-3">Record</th>
              <th className="px-4 py-3">Win %</th>
              <th className="px-4 py-3">Our RMSE</th>
              <th className="px-4 py-3">Line RMSE</th>
            </tr>
          </thead>
          <tbody>
            {[...decades.entries()].map(([d, ss]) => {
              const w = ss.reduce((a, s) => a + s.ats_w, 0);
              const l = ss.reduce((a, s) => a + s.ats_l, 0);
              const p = ss.reduce((a, s) => a + s.ats_p, 0);
              const g = ss.reduce((a, s) => a + s.games, 0);
              const our = ss.reduce((a, s) => a + s.our_rmse * s.games, 0) / g;
              const line = ss.reduce((a, s) => a + s.line_rmse * s.games, 0) / g;
              const pct = w / (w + l);
              return (
                <tr key={d} className="border-t border-zinc-800 light:border-zinc-200">
                  <td className="px-4 py-3 font-semibold">{d}s</td>
                  <td className="px-4 py-3 font-mono">{w}-{l}-{p}</td>
                  <td className={`px-4 py-3 font-mono font-semibold ${pct >= 0.524 ? "text-emerald-400 light:text-emerald-700" : "text-red-400 light:text-red-600"}`}>
                    {fmtPct(pct)}
                  </td>
                  <td className="px-4 py-3 font-mono text-zinc-400 light:text-zinc-600">{our.toFixed(2)}</td>
                  <td className="px-4 py-3 font-mono text-zinc-400 light:text-zinc-600">{line.toFixed(2)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="mt-2 text-xs text-zinc-500">
        52.4% is break-even against standard -110 vig. Green = profitable, red = not.
      </p>

      <h2 className="mt-12 font-display text-3xl font-semibold uppercase tracking-wide">Season by season</h2>
      <p className="mt-1 max-w-2xl text-[15px] text-zinc-400 light:text-zinc-600">
        Every season the model was tested on. Green ATS seasons beat the vig; the rest didn’t.
      </p>
      <div className="mt-4 overflow-x-auto rounded-xl border border-zinc-800 light:border-zinc-200">
        <table className="w-full min-w-[720px] text-sm">
          <thead className="sticky-head">
            <tr className="bg-zinc-900 text-left text-xs uppercase tracking-wider text-zinc-400 light:bg-zinc-100 light:text-zinc-600">
              <th className="px-4 py-3">Season</th>
              <th className="px-4 py-3">Games</th>
              <th className="px-4 py-3">Straight-up · all games</th>
              <th className="px-4 py-3">Our RMSE</th>
              <th className="px-4 py-3">Line RMSE</th>
              <th className="px-4 py-3">ATS record</th>
              <th className="px-4 py-3">ATS %</th>
            </tr>
          </thead>
          <tbody>
            {[...seasons].reverse().map((s) => (
              <tr key={s.season} className="border-t border-zinc-800 hover:bg-zinc-900/50 light:border-zinc-200 light:hover:bg-zinc-100">
                <td className="px-4 py-3 font-semibold">{s.season}</td>
                <td className="px-4 py-3 font-mono">{s.games}</td>
                <td className="px-4 py-3 font-mono">{fmtPct(s.straight_up_pct)}</td>
                <td className="px-4 py-3 font-mono text-zinc-400 light:text-zinc-600">{s.our_rmse.toFixed(2)}</td>
                <td className="px-4 py-3 font-mono text-zinc-400 light:text-zinc-600">{s.line_rmse.toFixed(2)}</td>
                <td className="px-4 py-3 font-mono">{s.ats_w}-{s.ats_l}-{s.ats_p}</td>
                <td className={`px-4 py-3 font-mono ${s.ats_pct != null && s.ats_pct >= 0.524 ? "text-emerald-400 light:text-emerald-700" : "text-zinc-400 light:text-zinc-600"}`}>
                  {s.ats_pct != null ? fmtPct(s.ats_pct) : "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-2 max-w-2xl text-xs leading-relaxed text-zinc-500">
        “Straight-up · all games” is a forecasting diagnostic: how often the model&rsquo;s
        favorite won, counted over every backtested game. It is not a published-pick
        record. Straight-up picks are published on every game card starting in January
        2027, and their record — counted only from the first board published with
        them, never backfilled — is the “Straight-up picks” figure in the live season
        summary above.
      </p>
    </div>
  );
}

function resultBadge(r?: "win" | "loss" | "push") {
  if (!r) return <span className="text-zinc-600 light:text-zinc-400">—</span>;
  const cls =
    r === "win" ? "bg-emerald-500/15 text-emerald-400 light:bg-emerald-600/15 light:text-emerald-700"
    : r === "loss" ? "bg-red-500/15 text-red-400 light:bg-red-600/15 light:text-red-600"
    : "bg-zinc-500/15 text-zinc-400 light:bg-zinc-500/15 light:text-zinc-600";
  return (
    <span className={`rounded px-2 py-0.5 text-xs font-bold uppercase ${cls}`}>{r}</span>
  );
}

function winPct(w: number, l: number): number | null {
  return w + l === 0 ? null : w / (w + l);
}

function LiveSeason({ log }: { log: SeasonLog }) {
  const weeks = Object.entries(log.weeks).sort(([a], [b]) => Number(b) - Number(a));
  if (weeks.length === 0) return null;

  let aw = 0, al = 0, ap = 0, ow = 0, ol = 0, op = 0;
  let sw = 0, sl = 0, sp = 0;
  let pw = 0, pl = 0, pp = 0;  for (const [, w] of weeks) {
    for (const p of w.picks) {
      if (p.result?.ats === "win") aw++; else if (p.result?.ats === "loss") al++; else if (p.result?.ats === "push") ap++;
      if (p.result?.ou === "win") ow++; else if (p.result?.ou === "loss") ol++; else if (p.result?.ou === "push") op++;
      if (p.result?.su === "win") sw++; else if (p.result?.su === "loss") sl++; else if (p.result?.su === "push") sp++;
    }
    if (w.parlay?.result === "win") pw++;
    else if (w.parlay?.result === "loss") pl++;
    else if (w.parlay?.result === "push") pp++;
  }

  return (
    <div className="mt-8">
      <h2 className="font-display text-3xl font-semibold uppercase tracking-wide">
        {log.season} season — live
        <span className="ml-3 rounded bg-red-500/15 px-2 py-0.5 align-middle font-sans text-xs font-bold uppercase tracking-wider text-red-300 light:bg-red-600/15 light:text-red-700">
          grading in progress
        </span>
      </h2>
      <p className="mt-1 text-sm text-zinc-400 light:text-zinc-600">
        This season’s picks, graded as games go final. Nothing hidden, nothing rewritten.
      </p>
      <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
        <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-4 light:border-zinc-200 light:bg-white">
          <div className="text-2xl font-extrabold">{aw}-{al}-{ap}</div>
          <div className="mt-0.5 text-sm font-semibold text-zinc-400 light:text-zinc-600">{fmtPct(winPct(aw, al))}</div>
          <div className="mt-1 text-xs text-zinc-500">Against the spread, {log.season}</div>
        </div>
        <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-4 light:border-zinc-200 light:bg-white">
          <div className="text-2xl font-extrabold">{ow}-{ol}-{op}</div>
          <div className="mt-0.5 text-sm font-semibold text-zinc-400 light:text-zinc-600">{fmtPct(winPct(ow, ol))}</div>
          <div className="mt-1 text-xs text-zinc-500">Over/under, {log.season}</div>
        </div>
        <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-4 light:border-zinc-200 light:bg-white">
          {sw + sl + sp > 0 ? (
            <>
              <div className="text-2xl font-extrabold">{sw}-{sl}-{sp}</div>
              <div className="mt-0.5 text-sm font-semibold text-zinc-400 light:text-zinc-600">{fmtPct(winPct(sw, sl))}</div>
              <div className="mt-1 text-xs text-zinc-500">Straight-up picks, {log.season} · published from Jan 2027</div>
            </>
          ) : (
            <>
              <div className="text-2xl font-extrabold">—</div>
              <div className="mt-0.5 text-sm font-semibold text-zinc-400 light:text-zinc-600">Starts with the next board</div>
              <div className="mt-1 text-xs text-zinc-500">Straight-up picks, {log.season} · published from Jan 2027, never backfilled</div>
            </>
          )}
        </div>
        <div className="rounded-xl border border-red-500/25 bg-red-500/[0.06] p-4 light:bg-red-50">
          <div className="text-2xl font-extrabold">{pw}-{pl}-{pp}</div>
          <div className="mt-0.5 text-sm font-semibold text-zinc-400 light:text-zinc-600">{fmtPct(winPct(pw, pl))}</div>
          <div className="mt-1 text-xs text-zinc-500">Parlay of the week, {log.season}</div>
        </div>
      </div>
      {weeks.map(([wn, w], i) => (
        <CollapsibleGroup
          key={wn}
          className="mt-6"
          defaultOpen={i === 0}
          header={
            <h3 className="text-sm font-bold uppercase tracking-wider text-zinc-400 light:text-zinc-600">
              Week {wn} {w.complete ? "" : "· partial"}
            </h3>
          }
        >
          {w.parlay && w.parlay.legs.length > 0 && (
            <div className="mt-2 flex flex-wrap items-center gap-2 rounded-xl border border-red-500/25 bg-red-500/[0.06] px-4 py-2.5 text-sm light:bg-red-50">
              <span className="font-bold text-red-200 light:text-red-700">Parlay:</span>
              <span className="text-zinc-300 light:text-zinc-700">
                {w.parlay.legs.map((l) => l.label).join(" · ")}
              </span>
              {resultBadge(w.parlay.result ?? undefined)}
            </div>
          )}
          <div className="mt-2 overflow-x-auto rounded-xl border border-zinc-800 light:border-zinc-200">
            <table className="w-full min-w-[720px] text-sm">
              <thead>
                <tr className="bg-zinc-900 text-left text-xs uppercase tracking-wider text-zinc-400 light:bg-zinc-100 light:text-zinc-600">
                  <th className="px-4 py-3">Game</th>
                  <th className="px-4 py-3">Score</th>
                  <th className="px-4 py-3">Spread pick</th>
                  <th className="px-4 py-3">ATS</th>
                  <th className="px-4 py-3">SU pick</th>
                  <th className="px-4 py-3">SU</th>
                  <th className="px-4 py-3">O/U pick</th>
                  <th className="px-4 py-3">O/U</th>
                </tr>
              </thead>
              <tbody>
                {w.picks.map((p) => (
                  <tr key={`${p.away_abbr}-${p.home_abbr}`} className="border-t border-zinc-800 light:border-zinc-200">
                    <td className="px-4 py-3">
                      <span className="font-semibold">{p.away_abbr} @ {p.home_abbr}</span>
                      <span className="ml-2 font-mono text-xs text-zinc-500 light:text-zinc-500">
                        {fmtSpread(p.line_spread, p.home_abbr, p.away_abbr)}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-mono">
                      {p.result ? `${p.result.away_score}-${p.result.home_score}` : "—"}
                    </td>
                    <td className="px-4 py-3 text-zinc-400 light:text-zinc-600">
                      {p.pick_spread
                        ? `${p.pick_spread_label ?? (p.pick_spread === "home" ? p.home_abbr : p.away_abbr)} (${fmtPct(p.cover_prob)})`
                        : "No play"}
                    </td>
                    <td className="px-4 py-3">{resultBadge(p.result?.ats)}</td>
                    <td className="px-4 py-3 text-zinc-400 light:text-zinc-600">
                      {p.su_pick
                        ? `${p.su_pick === "home" ? p.home_abbr : p.away_abbr} (${fmtPct(p.su_prob ?? null)})`
                        : "—"}
                    </td>
                    <td className="px-4 py-3">{resultBadge(p.result?.su)}</td>
                    <td className="px-4 py-3 text-zinc-400 light:text-zinc-600">
                      {p.pick_total
                        ? `${p.pick_total_label ?? (p.pick_total === "over" ? "Over" : "Under")} (${fmtPct(p.ou_prob)})`
                        : "No play"}
                    </td>
                    <td className="px-4 py-3">{resultBadge(p.result?.ou)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CollapsibleGroup>
      ))}
    </div>
  );
}
