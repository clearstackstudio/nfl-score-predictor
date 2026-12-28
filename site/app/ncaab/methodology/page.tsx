export default function NcaabMethodology() {
  const sections = [
    {
      n: "01",
      title: "The model",
      body: (
        <>
          <p>
            Every NCAAB team gets an <span className="font-semibold text-zinc-100 light:text-zinc-900">adjusted-efficiency rating</span>:
            offensive and defensive points per possession, plus tempo, all
            opponent-adjusted at prediction time. Ratings are
            exponentially-weighted moving averages — each game gets a weight of
            0.10, league-average priors drift slowly underneath (weight 0.005),
            and last season&rsquo;s rating carries 60% of its weight into
            November with the rest regressed toward average. Recent games count
            more than old ones, and a blowout against a bad team counts less
            than the same blowout against a good one.
          </p>
          <p>
            The <span className="font-semibold text-zinc-100 light:text-zinc-900">home edge is a fitted 5.04 points</span> —
            roughly twice the NBA&rsquo;s — and it drops to zero on neutral
            courts, which early-season multi-team events and holiday
            tournaments are full of.
          </p>
          <p>
            The transfer portal makes November uniquely noisy: rosters turn over
            almost completely every offseason. We <span className="font-semibold text-zinc-100 light:text-zinc-900">used to down-weight
            November updates by half</span> (0.5) and December by a quarter
            (0.75) — but a 2026 walk-forward test showed that was wrong. In the
            portal era the preseason prior is weak, so slow learning just
            anchored the model to bad ratings longer. Since October 2026 the
            model learns at full weight from game one, and early-season
            accuracy improved.
          </p>
          <p>
            From those ratings the model generates its own spread and total for
            each game, then compares them against the market line. Where our
            number disagrees with Vegas by at least 0.5 points on the spread
            (1 point on the total), we publish a pick with an estimated cover
            probability — and the track record grades exactly that same set of
            picks, nothing more selective.
          </p>
          <p>
            One correction is applied to the total before it is published
            (adopted December 28, 2026): the raw model total is{" "}
            <span className="font-semibold text-zinc-100 light:text-zinc-900">shrunk 25% toward the
            league-average total</span> — the expanding mean of actual totals
            across every lined game in the training data. A pre-registered
            study found our totals were systematically over-dispersed (spread
            too far from the league norm), and a live shadow run graded on
            identical games through December 27, 2026 confirmed the correction
            out of sample: totals RMSE 17.48 vs 17.58 unshrunk, and +1.63 more
            over/under winners per week. Only totals are shrunk; spreads are
            published exactly as the ratings produce them.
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
      title: "What’s different from the NBA model",
      list: [
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">Efficiency is the whole model:</span>, " in the NBA, efficiency feeds totals while Elo drives the spread. In college basketball, adjusted per-possession efficiency drives everything."],
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">A real home-court edge:</span>, " 5.04 fitted points vs the NBA's 2.75 — college crowds, student sections, and young teams far from home move numbers. Neutral courts get zero."],
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">Full-weight learning from game one:</span>, " the portal-era roster churn has no NBA equivalent, so the model learns fast from real games instead of anchoring to a weak preseason prior — a 2026 test showed down-weighting early updates made ratings worse."],
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">D1 only:</span>, " games count only when both teams are Division I — mirroring the CFB FBS-only rule. Exhibition games are excluded entirely."],
      ],
    },
    {
      n: "03",
      title: "The honest part",
      body: (
        <>
          <p>
            The verdict is plain: <span className="font-semibold text-zinc-100 light:text-zinc-900">no betting edge</span>.
            Walk-forward over 2013–2026 (64,267 regular and postseason games),
            the model&rsquo;s margin RMSE is <span className="font-semibold text-zinc-100 light:text-zinc-900">12.13 vs the closing line&rsquo;s 11.07</span> —
            1.06 points worse. Totals are 17.81 vs 16.79 — 1.02 points worse.
            The line is simply better at this than we are.
          </p>
          <p>
            Against the spread, at the 0.5-point disagreement threshold:{" "}
            <span className="font-semibold text-zinc-100 light:text-zinc-900">22,614-22,906-566 — 49.7%</span>.
            Breaking even at standard -110 vig requires 52.4%. Totals are
            18,789-18,545-228, <span className="font-semibold text-zinc-100 light:text-zinc-900">50.3%</span> — also
            below break-even.
          </p>
          <p>
            It&rsquo;s stable rather than decaying: ATS 48.9% (2013–16) →
            49.5% (2017–20) → 50.1% (2021–26) — improving, but no era comes
            close to an edge. The model is a competent forecaster (70.7%
            straight-up), but competence isn&rsquo;t profit.
          </p>
          <p>
            Re-run note — November 1, 2026: the first published backtest
            (October 2026) was missing the 2022–2024 seasons entirely; our
            data provider&rsquo;s monthly quota ran out mid-pull. Those
            seasons have been backfilled, and every figure on this page comes
            from the re-run on the complete, continuous dataset. The verdict
            did not move.
          </p>
          <p>
            This model is <span className="font-semibold text-zinc-100 light:text-zinc-900">not a betting tool</span>.
            Its honest role is a transparent prior for the site: the numbers on the track-record
            page, not marketing. Any future claim of edge has to clear the same walk-forward
            bar, with the line as benchmark.
          </p>
          <p>
            The parlay of the night is built differently (changed December 20, 2026):
            its legs are moneyline picks from the Top-Confidence tier — the
            model&rsquo;s straight-up favorite in games where that favorite&rsquo;s
            win probability is at least 90% — up to three legs, highest probability
            first. Fewer than two tier games on a slate means no parlay that night.
            The earlier version parlayed the three highest cover/total probabilities,
            51–53% each: a ~13% ticket that went 2-39. The tier legs are mismatch
            games the market prices the same way we do, so the payout is short —
            the point is a parlay that reflects what the model actually knows,
            not a lottery ticket.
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
            Like every sport on this site, the cover probabilities used to come
            from a textbook formula — how far our number sat from the Vegas
            line, in units of typical game noise. The 2026-10-09 recalibration
            project showed that formula was systematically overconfident: the
            gap between our number and the line is mostly our error, not our
            insight.
          </p>
          <p>
            So every published probability is mapped through the actual hit
            rates from this model&rsquo;s walk-forward backtest. A number we
            publish as 55% is a number that hit about 55% in testing. For
            NCAAB, the empirical curves are <span className="font-semibold text-zinc-100 light:text-zinc-900">nearly
            flat at 0.50 from day one</span> — most picks show probabilities
            near a coin flip, and that is the data telling the truth, not the
            model being modest. The picks themselves (which side, over or
            under) are unchanged; only the probabilities got honest. We
            re-check the calibration regularly and will refit the curve if it
            drifts.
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
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">Walk-forward:</span>, " games are processed in chronological order. Each prediction is made from ratings built only on games already played — the model never learns from the game it’s predicting. Hyperparameters were tuned on a held-out split, not the test games."],
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">No line as input:</span>, " ratings come from game results and efficiency only."],
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">Closing lines as benchmark:</span>, " every historical pick is graded against the actual closing spread and total from CollegeBasketballData (median across books)."],
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">Full history published:</span>, " every D1 season from 2013 through 2026 — regular season, conference tournaments, NCAA and NIT — not a cherry-picked hot streak. Code is open source."],
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">Exhibitions excluded:</span>, " exhibition and preseason games are excluded from training and from the backtest — the model was validated on regular and postseason games only. Any exhibition that lands on a card is flagged experimental."],
        [<span key="k" className="font-semibold text-zinc-100 light:text-zinc-900">Data-quality guard:</span>, " the raw box-score pace field has known garbage values (the 2013 season's pace is on an inflated scale); the model sanitizes possessions before they touch a rating."],
      ],
    },
    {
      n: "06",
      title: "A worked example: from a spread to a probability",
      body: (
        <>
          <p>
            The ratings produce a margin — say, a team by 4. A margin is not a
            probability, so the last step is a formula: the normal cumulative
            distribution, Φ, which asks how often a team favored by that much
            actually wins, given how noisy college basketball margins are:
          </p>
          <p className="rounded-xl border border-white/10 bg-black/30 px-4 py-3 font-mono text-[13px] leading-relaxed text-zinc-100 light:border-zinc-200 light:bg-zinc-50 light:text-zinc-900">
            P(win) = Φ( predicted margin ÷ σ ), σ = 12.3 points
          </p>
          <p>
            The σ is the model&rsquo;s margin RMSE — how wrong the predicted
            margin usually is. Worked:{" "}
            <span className="font-semibold text-zinc-100 light:text-zinc-900">Φ(4 ÷ 12.3) = Φ(0.33) ≈ 63%</span>.
            Run against the closing spread instead of zero, the same formula
            gives the raw cover probability, and the calibration map described
            on this page then adjusts it to the hit rate that edge actually
            produced in the backtest. Totals work identically, with σ = 18.2.
          </p>
        </>
      ),
    },
  ];

  return (
    <div className="max-w-3xl">
      <div className="flex items-center gap-3 text-xs font-semibold uppercase tracking-[0.18em] text-red-500/90 light:text-red-700">
        <span className="h-px w-8 bg-red-500/60 light:bg-red-600/70" aria-hidden="true" />
        NCAAB · How it works
      </div>
      <h1 className="mt-3 font-display text-5xl font-semibold uppercase leading-[0.95] tracking-wide">
        Method<span className="text-red-500 light:text-red-600">ology</span>
      </h1>
      <p className="mt-4 text-[15px] text-zinc-400 light:text-zinc-600">
        How the NCAAB picks are made — and what we honestly claim about them.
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
