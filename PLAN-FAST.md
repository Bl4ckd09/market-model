# Faster test plan

Written on 23 December 2026, before any release time or minute price was downloaded.

**Question.** If we act two minutes after the filing appears at the SEC, does Jev's reading improve a prediction of the move up to the next close?

**Releases.** The same 6,000 as in `PLAN.md`, with the same date split. Their five-day results have been seen, so a good result here is only a hint. It must be confirmed on releases filed after 11 December 2026.

**Time.** The SEC acceptance time. News wires are often earlier, so part of the move may already be over.

**Trade.** The entry is the last national best bid and offer two minutes after acceptance. The exit is the first regular market close at least 60 minutes after entry. The result is the stock's return minus the return of SPY over the same minutes.

**Left out, and counted.** Filings accepted outside 04:00 to 19:55 New York time or on a day with no trading. Quotes that are missing, crossed or more than 15 minutes old. Quotes with a spread above 5%. Stocks below $5 or $1 million of daily trading, as before.

**Models, same settings and code as before.**
1. Prices only: the move from the last close to entry, returns over 1, 5, 20 and 120 days before, volatility, volume, spread, and whether the market was open.
2. Prices and Jev's answers.
3. Jev's direct guess alone.

**Main measure.** Rank correlation in the test half, model 2 minus model 1, with a 95% range that redraws whole weeks. **Jev helps** only if that range is above zero.

**Second measure.** Top fifth minus bottom fifth, after costs. The cost for each stock is half the spread seen at entry plus 0.05% at exit.

The test half is scored once.
