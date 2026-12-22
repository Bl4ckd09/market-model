# Test plan

Written on 22 December 2026, before any release was downloaded or any model was trained.

**Question.** Does adding Jev's reading of an earnings release improve a prediction of whether the stock beats the market over the next days?

**Data.** US earnings releases (8-K item 2.02, exhibit 99.1) filed from 2 January 2025 to 11 December 2026. A random sample, seed 1606, of about 6,000 that have prices.

**Trade.** Buy at the open of the first trading day after the filing date. Sell at the close four trading days later, so the trade covers five trading days. The result is the stock's return minus the return of SPY over the same days. Entry is one day late for releases that came out before the market opened. That is deliberate, because the filing time is not in the data.

**Filter.** Price of at least $5 and median daily trading of at least $1 million over the 20 days before entry.

**Split.** By date, never at random. The older half trains. The newer half tests. Releases whose trade overlaps the split date are dropped.

**Models, all with the same settings.**
1. Prices only: the reaction on the filing date, returns over 5, 20 and 120 days, volatility, trading volume.
2. Prices and word counts from the release.
3. Prices and Jev's answers.
4. Jev's direct guess alone.

**Main measure.** Rank correlation between the prediction and the result in the test half, for model 3 minus model 1. The 95% range redraws whole filing weeks.

**Jev helps** only if that range is above zero. Second measure: average result of the top fifth of predictions minus the bottom fifth, after 0.2% cost for each side.

**Settings are fixed by cross-validation inside the training half.** The test half is scored once. Any later change is reported as a later change.

**Known limits.**
- Yahoo often has no prices for companies that have closed or been bought. The share without prices is reported.
- Jev may have seen some of these releases, and what happened next, in training. A gain here needs a live test on new releases.
- No analyst forecasts are used.
