import type { Metadata } from "next";
import rankings from "../../data/power_rankings.json";

export const metadata: Metadata = {
  title: "NFL power rankings",
  description:
    "Honest Line NFL power rankings: the model's own internal team ratings — expected margin vs an average team on a neutral field. Predictive, not a resume ranking.",
  alternates: { canonical: "/rankings" },
};

type Team = {
  rank: number;
  team: string;
  abbr: string;
  rating: number;
  off: number;
  def: number;
  prev_rank: number | null;
};

const doc = rankings as {
  season: number;
  week: number;
  updated: string;
  note: string;
  teams: Team[];
};

function movement(t: Team) {
  if (t.prev_rank == null) return { arrow: "–", cls: "text-zinc-500", label: "new" };
  const d = t.prev_rank - t.rank;
  if (d > 0) return { arrow: `▲ ${d}`, cls: "text-emerald-400 light:text-emerald-600", label: `up ${d}` };
  if (d < 0) return { arrow: `▼ ${-d}`, cls: "text-red-400 light:text-red-600", label: `down ${-d}` };
  return { arrow: "–", cls: "text-zinc-500", label: "unchanged" };
}

export default function Rankings() {
  const teams = doc.teams;
  return (
    <div>
      <div className="flex items-center gap-3 text-xs font-semibold uppercase tracking-[0.18em] text-red-500/90 light:text-red-700">
        <span className="h-px w-8 bg-red-500/60 light:bg-red-600/70" aria-hidden="true" />
        The model&apos;s own ratings · updated {doc.updated}
      </div>
      <h1 className="mt-3 font-display text-5xl font-semibold uppercase leading-[0.95] tracking-wide">
        Power <span className="text-red-500 light:text-red-600">rankings</span>
      </h1>
      <p className="mt-4 max-w-2xl text-[15px] leading-relaxed text-zinc-400 light:text-zinc-600">
        These are the Honest Line model&apos;s internal predictive ratings — the same
        numbers behind every weekly pick. A team&apos;s rating is its expected margin
        against an average NFL team on a neutral field, built only from play-by-play
        efficiency, opponent-adjusted. This is not a resume ranking: it doesn&apos;t
        care about win-loss records or headlines, and it moves only when games are
        played. Like everything here, it&apos;s published to be checked, not believed.
      </p>

      <div className="mt-8 overflow-hidden rounded-2xl border border-zinc-800 light:border-zinc-200">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-zinc-800 bg-zinc-900/60 text-left text-xs uppercase tracking-wider text-zinc-500 light:border-zinc-200 light:bg-zinc-100">
              <th className="px-4 py-3 font-semibold">#</th>
              <th className="px-4 py-3 font-semibold">Team</th>
              <th className="px-4 py-3 text-right font-semibold">Rating</th>
              <th className="px-4 py-3 text-right font-semibold">Offense</th>
              <th className="px-4 py-3 text-right font-semibold">Defense</th>
              <th className="px-4 py-3 text-right font-semibold">Trend</th>
            </tr>
          </thead>
          <tbody>
            {teams.map((t) => {
              const m = movement(t);
              const top = t.rank <= 3;
              return (
                <tr
                  key={t.abbr}
                  className="border-b border-zinc-800/60 last:border-0 hover:bg-white/[0.03] light:border-zinc-100 light:hover:bg-zinc-50"
                >
                  <td className="px-4 py-2.5">
                    <span
                      className={`inline-flex h-7 w-7 items-center justify-center rounded-md text-xs font-extrabold ${
                        top
                          ? "bg-red-500/15 text-red-300 light:bg-red-100 light:text-red-800"
                          : "bg-zinc-800/60 text-zinc-300 light:bg-zinc-100 light:text-zinc-600"
                      }`}
                    >
                      {t.rank}
                    </span>
                  </td>
                  <td className="px-4 py-2.5">
                    <span className="font-semibold text-zinc-100 light:text-zinc-900">{t.team}</span>{" "}
                    <span className="text-xs text-zinc-500">{t.abbr}</span>
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono font-bold text-zinc-100 light:text-zinc-900">
                    {t.rating > 0 ? "+" : ""}
                    {t.rating.toFixed(1)}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono text-zinc-300 light:text-zinc-700">
                    {t.off > 0 ? "+" : ""}
                    {t.off.toFixed(1)}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono text-zinc-300 light:text-zinc-700">
                    {t.def > 0 ? "+" : ""}
                    {t.def.toFixed(1)}
                  </td>
                  <td className={`px-4 py-2.5 text-right font-mono text-xs font-bold ${m.cls}`} title={m.label}>
                    {m.arrow}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <p className="mt-6 max-w-2xl text-sm leading-relaxed text-zinc-500 light:text-zinc-600">
        Ratings refresh with each weekly model run. A positive rating means the model
        would favor the team on a neutral field; negative means it would be an underdog.
        The rating splits into its two halves: Offense is points per game scored above
        a league-average offense, and Defense is points per game prevented versus an
        average offense — positive is better on both, and the two add up to the rating.
        For how the ratings are built, see the methodology page. For whether they beat
        Vegas, see the track record — 45 seasons, nothing hidden.
      </p>
    </div>
  );
}
