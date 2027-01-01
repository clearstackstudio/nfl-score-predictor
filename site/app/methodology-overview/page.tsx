import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "How the Honest Line models work",
  description:
    "How the Honest Line models produce their numbers across all six leagues — NFL, college football, NBA, college basketball, NHL, and MLB — how they were tested before they were trusted, and how the public record of every pick is kept.",
  alternates: { canonical: "/methodology-overview" },
};

export default function MethodologyOverview() {
  const sections = [
    {
      n: "01",
      title: "The shared approach",
      body: (
        <>
          <p>Every model follows the same discipline:</p>
        </>
      ),
      list: [
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">Ratings from performance, not prices:</span>, " each team carries offensive and defensive ratings (or the sport’s equivalent — Elo, adjusted efficiency, expected goals, park-adjusted runs) built only from games already played."],
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">Walk-forward testing:</span>, " before any model publishes a live pick, it is re-run through history in chronological order, each prediction made only from information available at the time, and graded against historical closing lines. No peeking, no hindsight-tuned parameters."],
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">Pre-registered changes:</span>, " when we test an improvement, the test — hypothesis, data window, and the bar it has to clear — is written down before it runs. Changes that clear the bar are adopted and dated; changes that don’t are rejected, and the rejections are documented too (the NFL methodology records a quarterback-form test that failed its pre-set bars in October 2026 and was discarded)."],
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">Empirical calibration:</span>, " published probabilities are mapped through the models’ actual backtest hit rates, not read off a textbook formula. When we checked the textbook formula in October 2026, it was systematically overconfident — in the NFL model a published 77% was hitting about 45% — so we replaced it. A probability we publish as 55% is a probability that hit about 55% in testing."],
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">No edge claimed:</span>, " at standard −110 odds a bettor needs about 52.4% against the spread to break even. Our backtests do not clear that bar, and we say so on every league’s page. The product is calibration and transparency: honest probabilities and a complete public record."],
      ],
    },
    {
      n: "02",
      title: "NFL",
      body: (
        <>
          <p>
            Team ratings are built from play-by-play EPA (expected points added per
            play) over a trailing window, adjusted for schedule strength, with a
            game&rsquo;s weight halving roughly every eight games. Pace converts
            efficiency into a projected spread and total. Around that core sit
            adjustments the backtest earned: starting-quarterback changes shift the
            offensive rating by a regressed measure of the gap between passers; wind
            in outdoor stadiums lowers our total about a point per mph above 10
            (capped at 8); indoor games get +3 points; and since October 2026,
            turnover plays count at half weight in the ratings, because takeaway EPA
            barely persists season to season (correlation ≈ 0.08) — in a
            pre-registered walk-forward test that change cut margin error from 14.4
            to 14.1 points across 2021–24. If our number sits more than a touchdown
            from the market, we publish no pick at all: extreme disagreement with a
            sharp market is more likely our error than our edge. The weekly parlay
            is built only from published picks the model rates at 55% or better to
            cover — most weeks, none qualify and there is no parlay.
          </p>
        </>
      ),
    },
    {
      n: "03",
      title: "College football (CFB)",
      body: (
        <>
          <p>
            The college model rates FBS teams on per-play PPA (predicted points
            added) with garbage time excluded and games against FCS opponents
            dropped entirely — 70-point blowouts of overmatched teams add noise,
            not signal. Because college pace ranges from 60 to 90 plays a game,
            efficiency ratings are re-scaled by each matchup&rsquo;s expected pace
            before becoming a spread and total. Picks publish where our number
            disagrees with the market by at least half a point on the spread (a
            full point on the total), and a total more than about eight points from
            the market is never published. Our raw totals run hot, so predicted
            totals are shrunk toward the league scoring average; since December 11,
            2026 (change &ldquo;C1,&rdquo; adopted after a pre-registered live
            shadow run over Weeks 10–14), the model keeps 40% of its total&rsquo;s
            deviation from that average — the shadow showed totals RMSE improving
            from 16.17 to 15.93 with about one extra totals winner per week. Wind
            is the only weather adjustment: a point per mph above 12, capped at 4,
            for outdoor non-neutral-site games only. The walk-forward backtest
            covers 8,947 games back to 2014.
          </p>
        </>
      ),
    },
    {
      n: "04",
      title: "NBA",
      body: (
        <>
          <p>
            Spreads come from a margin-adjusted Elo: a fitted home edge of 2.75
            points, a k-factor of 26, and half of last season&rsquo;s rating
            carrying into October. Totals come from a separate pace-aware
            efficiency model (points per 100 possessions, for and against). One
            contextual adjustment survived walk-forward testing: rest — a team
            gets +0.58 points per rest-day difference against a more-rested
            opponent, a small term that improved both margin and total error
            across 18,552 backtested games. A second live adjustment handles star
            absences: when a 2026 All-Star selection is confirmed out, the margin
            moves 1.5 points per absent star, a value fitted in an October 2026
            walk-forward study. Picks publish at a 1.5-point disagreement
            threshold. The honest verdict is printed on the model&rsquo;s page:
            over 2008–2023 the model graded 50.4% against the spread
            (5,466-5,370-179) with a margin error of 12.50 points against the
            closing line&rsquo;s 12.18 — a decent forecaster, no betting edge. We
            compute totals but no longer publish totals picks; the walk-forward
            has them at 48.3%, worse than a coin flip.
          </p>
        </>
      ),
    },
    {
      n: "05",
      title: "College basketball (NCAAB)",
      body: (
        <>
          <p>
            Adjusted per-possession efficiency drives everything: offensive and
            defensive points per possession plus tempo, opponent-adjusted, updated
            as an exponentially weighted moving average (each game carries weight
            0.10), with 60% of last season&rsquo;s rating carrying into November.
            The fitted home-court edge is 5.04 points — roughly twice the
            NBA&rsquo;s — and drops to zero on neutral courts. Only Division I vs.
            Division I games count; exhibitions are excluded. The walk-forward
            covers 64,267 games from 2013–2026: 49.7% against the spread
            (22,614-22,906-566), 50.3% on totals, 70.7% straight up — competent,
            below break-even, and published as exactly that. One correction is
            applied to totals before publication (adopted December 28, 2026,
            &ldquo;N3&rdquo;): the raw model total is shrunk 25% toward the
            league-average total, because a pre-registered study found our totals
            systematically over-dispersed; a live shadow graded on identical games
            through December 27 confirmed it out of sample (totals RMSE 17.48 vs.
            17.58 unshrunk, +1.63 over/under winners per week). Spreads are not
            shrunk. The nightly parlay is built from the Top-Confidence tier —
            straight-up favorites the model prices at 90% or better to win — and
            doesn&rsquo;t run at all on slates with fewer than two such games.
          </p>
        </>
      ),
    },
    {
      n: "06",
      title: "NHL",
      body: (
        <>
          <p>
            The hockey model projects expected goals from team ratings and converts
            them to win probabilities. It is a frozen specification, version 1.1 —
            the original model plus a rest term, adopted October 20, 2026 — with a
            home-ice value of 0.20 goals and a calibration map fitted on a
            4,573-game discovery set, where its calibrated Brier score was 0.2347.
            Win probabilities are published against consensus market lines (the
            median across US books), and totals plays are flagged where the
            model&rsquo;s total differs from the market&rsquo;s by at least half a
            goal — a threshold set in advance, not tuned to results. The NHL
            section launched publicly on November 6, 2026, on the same
            publish-before, grade-after rules as every other league here.
          </p>
        </>
      ),
    },
    {
      n: "07",
      title: "MLB",
      body: (
        <>
          <p>
            Baseball has no meaningful point spread, so the model works in win
            probability. Teams carry park-adjusted exponential runs ratings —
            separate offense and defense numbers, with runs first adjusted by
            expanding park factors (100-game shrinkage prior) so a Coors slugfest
            and a Petco pitchers&rsquo; duel aren&rsquo;t judged on raw runs. The
            fitted parameters are a home edge of 0.130 runs, a slow learning rate
            (alpha = 1/40 — baseball&rsquo;s long season rewards slow learning),
            and 25% prior-season carryover. Thirty neutral-site games (the Tokyo,
            London, and other special-event series, plus hurricane relocations)
            get zero home edge. The predicted run margin converts to a win
            probability through a normal CDF with sigma 4.135 fitted on tuning
            residuals, and published probabilities then pass through a Platt
            recalibration fitted October 10, 2026, which corrected tail
            overconfidence in the raw values. Moneyline picks publish where the
            model&rsquo;s probability differs from the market&rsquo;s implied
            probability by at least 0.05. The walk-forward covers 22,765 games,
            2012–2021: the model picks the winner 55.6% straight up, with a Brier
            score of 0.2444 against the closing line&rsquo;s 0.2402 — again, a
            competent forecaster and no betting edge, and the page says so. A
            probable-pitcher adjustment is designed but deliberately unclaimed:
            the historical data has no pitcher column, so it has never been
            backtested, and it will claim nothing until it is measured.
          </p>
        </>
      ),
    },
    {
      n: "08",
      title: "How the track record is kept",
      body: (
        <>
          <p>
            Every pick is published before its game starts. Once a game tips off,
            the pick is frozen — it cannot be edited, moved, or quietly deleted,
            and a parlay freezes the moment its first leg starts. After the game,
            every pick is graded in public against the closing line and added to a
            permanent track record for its league: winners and losers with the
            same prominence, losing weeks included, and the record is never reset
            to make a bad stretch disappear. Each Monday we publish a weekly recap
            of what the picks got right and wrong. The full backtest histories —
            all 45 NFL seasons in the Elo study, every CFB season from 2014, NBA
            2008–2023, NCAAB 2013–2026, MLB 2012–2021 — are published rather than
            cherry-picked, the calibration data is public so anyone can check
            whether our 60%s happen 60% of the time, and the code is open source.
          </p>
          <p>
            We don&rsquo;t sell picks, we don&rsquo;t offer guarantees, and
            nothing here is betting advice. If a model develops a real edge, the
            track record will show it. If it doesn&rsquo;t, the track record will
            show that too.
          </p>
        </>
      ),
    },
  ];

  return (
    <div className="max-w-3xl">
      <div className="flex items-center gap-3 text-xs font-semibold uppercase tracking-[0.18em] text-red-500/90 light:text-red-700">
        <span className="h-px w-8 bg-red-500/60 light:bg-red-600/70" aria-hidden="true" />
        Methodology · All six leagues
      </div>
      <h1 className="mt-3 font-display text-5xl font-semibold uppercase leading-[0.95] tracking-wide">
        How the models <span className="text-red-500 light:text-red-600">work</span>
      </h1>
      <p className="mt-4 text-[15px] leading-relaxed text-zinc-400 light:text-zinc-600">
        Honest Line publishes model-generated spreads, totals, and win
        probabilities for six leagues — NFL, college football, NBA, college
        basketball, NHL, and MLB — next to the current market line for every
        game. This page explains, in one place, how those numbers are produced,
        how they were tested before they were trusted, and how the public record
        of them is kept.
      </p>
      <p className="mt-4 text-[15px] leading-relaxed text-zinc-400 light:text-zinc-600">
        One rule governs every model on the site:{" "}
        <span className="font-semibold text-zinc-100 light:text-zinc-900">
          the betting line is never an input.
        </span>{" "}
        Each model forms its own opinion from team performance data only —
        efficiency, scoring, pace, schedule strength, rest, and similar
        fundamentals. The market line appears afterward, as the benchmark the
        opinion is measured against. A model that copies the market can never
        tell you anything the market hasn&rsquo;t already said, so ours are
        built to have an opinion first and be graded second.
      </p>

      {sections.map((s) => (
        <section
          key={s.n}
          className="mt-8 rounded-2xl border border-white/10 bg-zinc-900/40 p-6 sm:p-8 light:border-zinc-200 light:bg-white"
        >
          <div className="flex items-baseline gap-4">
            <span className="tnum font-display text-lg font-semibold text-red-500/80 light:text-red-700">
              {s.n}
            </span>
            <h2 className="font-display text-2xl font-semibold uppercase tracking-wide">
              {s.title}
            </h2>
          </div>
          {s.body && (
            <div className="mt-4 space-y-4 text-[15px] leading-relaxed text-zinc-300 light:text-zinc-700">
              {s.body}
            </div>
          )}
          {s.list && (
            <ul className="mt-4 space-y-3 text-[15px] leading-relaxed text-zinc-300 light:text-zinc-700">
              {s.list.map((item, i) => (
                <li key={i} className="flex gap-3">
                  <span
                    className="mt-[9px] h-1.5 w-1.5 shrink-0 rounded-full bg-red-500/70 light:bg-red-600"
                    aria-hidden="true"
                  />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      ))}

      <p className="mt-8 text-[15px] leading-relaxed text-zinc-400 light:text-zinc-600">
        See the receipts: the{" "}
        <Link href="/track-record" className="underline hover:text-zinc-300 light:hover:text-zinc-900">
          track records
        </Link>{" "}
        and the{" "}
        <Link href="/calibration" className="underline hover:text-zinc-300 light:hover:text-zinc-900">
          calibration data
        </Link>{" "}
        are public for every league, and{" "}
        <Link href="/how-it-works" className="underline hover:text-zinc-300 light:hover:text-zinc-900">
          How it works
        </Link>{" "}
        is the short version of this page.
      </p>
    </div>
  );
}
