export default function CfbMethodology() {
  const sections = [
    {
      n: "01",
      title: "The model",
      body: (
        <>
          <p>
            Every FBS team gets two ratings — offensive and defensive efficiency —
            built from per-play PPA (predicted points added), garbage time excluded,
            over a trailing window of about one season&rsquo;s worth of games, adjusted
            for schedule strength. Recent games count more than old ones — a
            team&rsquo;s rating now is driven by how it&rsquo;s playing <span className="font-semibold text-zinc-100 light:text-zinc-900">lately</span>,
            not by last October. A team that piles up PPA against bad defenses gets
            less credit than one that does it against good ones.
          </p>
          <p>
            Per-play matters more in college than anywhere: pace ranges from 60 to 90
            plays a game, so raw totals would reward fast teams for being fast. Ratings
            are efficiency, then re-scaled by each <span className="font-semibold text-zinc-100 light:text-zinc-900">matchup&rsquo;s expected pace</span> —
            the average of the two teams&rsquo; trailing plays per game — to produce
            our spread and total. A shootout between two tempo teams gets a higher
            total than the same efficiencies at a crawl.
          </p>
          <p>
            One correction we apply on purpose: our raw totals run hot. When we tested
            the model across twelve backtest seasons (October 2026), the further our
            total sat from the sport&rsquo;s scoring average, the more likely we — not
            the market — were the wrong ones. So every predicted total is pulled back
            toward that average before we compare it to the line. The original version
            pulled it 30% of the way back, and in walk-forward testing that single
            change improved total accuracy in 11 of 11 seasons. Since December 11,
            2026 the pull is stronger — change C1, adopted after a pre-registered
            live shadow run over Weeks 10–14: a predicted total now keeps only 40%
            of its deviation from the scoring average (a 60% pull toward it), which
            in the shadow cut totals RMSE from 16.17 to 15.93. It does not
            manufacture an edge — our totals picks still grade about 50% — it just
            makes the number we publish closer to the truth.
          </p>
          <p>
            From those ratings the model generates its own spread and total for each
            game, then compares them against the market line. Where our number disagrees
            with Vegas by at least half a point on the spread (a full point on the total),
            we publish a pick with an estimated cover probability — and the track record
            grades exactly that same set of picks, nothing more selective.
          </p>
          <p>
            One safety valve: if our total is more than about eight points from the market
            total, we publish no total pick at all. An extreme disagreement is more likely
            our model being wrong than the market being wrong — October 2026&rsquo;s NFL model
            learned that lesson the expensive way, and the college side inherited the fix.
          </p>
          <p>
            Weather gets exactly one adjustment: wind. For outdoor games — never
            domes, never neutral sites — our total comes down in real wind, by a
            point per mph above 12, capped at 4 points. College wind hurts scoring
            less than pro wind does; an earlier attempt to borrow the NFL model&rsquo;s
            stronger adjustment overcorrected, so this one is fitted to college
            games specifically and validated the same walk-forward way.
          </p>
          <p>
            The betting line is <span className="font-semibold text-zinc-100 light:text-zinc-900">never</span> an
            input to the model. It is only the benchmark we measure against.
          </p>
        </>
      ),
    },
    {
      n: "02",
      title: "What’s different from the NFL model",
      list: [
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">FBS vs. FBS only:</span>, " games against FCS opponents are excluded — 70-point blowouts of overmatched teams add noise, not signal."],
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">Garbage time excluded:</span>, " at the data source. College backups play entire fourth quarters of blowouts; counting those plays would poison the ratings."],
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">Less prior-season weight:</span>, " the transfer portal era turns over rosters fast, so last season&rsquo;s rating carries less into September than in the NFL model."],
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">Bigger home edge:</span>, " campus home fields are worth more than NFL stadiums — the model starts from a larger home-field value, calibrated in the backtest."],
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">Neutral sites:</span>, " bowl games and kickoff classics get no home edge at all."],
      ],
    },
    {
      n: "03",
      title: "The honest part",
      body: (
        <>
          <p>
            The college market is less efficient than the NFL&rsquo;s — fewer sharp dollars,
            130+ teams, wild talent gaps. That means a real edge is <span className="font-semibold text-zinc-100 light:text-zinc-900">more
            plausible</span> here than on Sundays. But &ldquo;plausible&rdquo; is not a result.
          </p>
          <p>
            So we claim nothing until the backtest does. The win we&rsquo;re chasing is{" "}
            <span className="font-semibold text-zinc-100 light:text-zinc-900">calibration and transparency</span>:
            honest probabilities, every pick published before kickoff, and a complete public
            record — winners and losers — that anyone can audit. If the model develops a real
            edge against college lines, the track record will show it. If it doesn&rsquo;t, the
            track record will show that too.
          </p>
        </>
      ),
    },
    {
      n: "04",
      title: "How the probabilities are calibrated",
      body: (
        <>
          <p>
            The cover probabilities on our picks used to come straight from a
            textbook formula — how far our number sat from the Vegas line, in
            units of typical game noise. On 2026-10-09 we checked that formula
            against our own walk-forward backtest, and it was systematically
            overconfident: a published 78% was hitting about 50%. The gap
            between our number and the line turned out to be mostly our error,
            not our insight.
          </p>
          <p>
            So we replaced it with an empirical calibration: every published
            probability is mapped through the actual hit rates from the
            backtest. A number we publish as 55% is a number that hit about
            55% in testing. Because the honest curve is nearly flat, most
            picks now show probabilities near 50% — that is the data telling
            the truth, not the model being modest. The picks themselves (which
            side, over or under) are unchanged; only the probabilities got
            honest. We re-check the calibration regularly and will refit the
            curve if it drifts.
          </p>
          <p>
            The full evidence — the backtest curves plus this season&rsquo;s live receipts — is on
            the <a href="/calibration" className="font-semibold text-emerald-400 underline decoration-emerald-400/40 underline-offset-4 hover:decoration-emerald-400 light:text-emerald-700">calibration page</a>.
          </p>
        </>
      ),
    },
    {
      n: "05",
      title: "How the backtest stays honest",
      list: [
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">Walk-forward:</span>, " games are processed in chronological order. Each prediction is made from ratings built only on games already played — the model never learns from the game it’s predicting."],
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">No line as input:</span>, " ratings come from play efficiency only."],
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">Closing lines as benchmark:</span>, " every historical pick is graded against the actual closing spread and total (median across providers)."],
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">Full history published:</span>, " every season from 2014 on, not a cherry-picked hot streak. Code is open source."],
      ],
    },
    {
      n: "06",
      title: "A worked example: from a spread to a probability",
      body: (
        <>
          <p>
            The ratings produce a margin — say, a team by 10. A margin is not a
            probability, so the last step is a formula: the normal cumulative
            distribution, Φ, which asks how often a team favored by that much
            actually wins, given how noisy college football margins are:
          </p>
          <p className="rounded-xl border border-white/10 bg-black/30 px-4 py-3 font-mono text-[13px] leading-relaxed text-zinc-100 light:border-zinc-200 light:bg-zinc-50 light:text-zinc-900">
            P(win) = Φ( predicted margin ÷ σ ), σ = 17.8 points
          </p>
          <p>
            The σ is the restated backtest&rsquo;s margin RMSE — how wrong the
            predicted margin usually is. Worked:{" "}
            <span className="font-semibold text-zinc-100 light:text-zinc-900">Φ(10 ÷ 17.8) = Φ(0.56) ≈ 71%</span>.
            Run against the closing spread instead of zero, the same formula
            gives the raw cover probability, and the calibration map described
            on this page then adjusts it to the hit rate that edge actually
            produced across 8,947 backtested games. Totals work identically,
            with σ = 17.7.
          </p>
        </>
      ),
    },
  ];

  return (
    <div className="max-w-3xl">
      <div className="flex items-center gap-3 text-xs font-semibold uppercase tracking-[0.18em] text-red-500/90 light:text-red-700">
        <span className="h-px w-8 bg-red-500/60 light:bg-red-600/70" aria-hidden="true" />
        College football · How it works
      </div>
      <h1 className="mt-3 font-display text-5xl font-semibold uppercase leading-[0.95] tracking-wide">
        Method<span className="text-red-500 light:text-red-600">ology</span>
      </h1>
      <p className="mt-4 text-[15px] text-zinc-400 light:text-zinc-600">
        How the college picks are made — and what we honestly claim about them.
      </p>

      {sections.map((s) => (
        <section key={s.n} className="mt-8 rounded-2xl border border-white/10 bg-zinc-900/40 p-6 sm:p-8 light:border-zinc-200 light:bg-white">
          <div className="flex items-baseline gap-4">
            <span className="tnum font-display text-lg font-semibold text-red-500/80 light:text-red-700">{s.n}</span>
            <h2 className="font-display text-2xl font-semibold uppercase tracking-wide">{s.title}</h2>
          </div>
          {s.body && (
            <div className="mt-4 space-y-4 text-[15px] leading-relaxed text-zinc-300 light:text-zinc-700">{s.body}</div>
          )}
          {s.list && (
            <ul className="mt-4 space-y-3 text-[15px] leading-relaxed text-zinc-300 light:text-zinc-700">
              {s.list.map((item, i) => (
                <li key={i} className="flex gap-3">
                  <span className="mt-[9px] h-1.5 w-1.5 shrink-0 rounded-full bg-red-500/70 light:bg-red-600" aria-hidden="true" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      ))}
    </div>
  );
}
