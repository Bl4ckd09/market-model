# market-model

I wanted to know if an AI model that reads earnings releases could help predict stock moves. Then I tried two simple trend rules. For each of the five tests I wrote the rules down first and scored the test data once.

**Historical results.** The numbers below come from the original runs. Tests 1 to 3
used the full test period to pick the top and bottom fifths. Those spreads
describe a retrospective comparison. A trader could not have known the cutoffs
at entry. Test 2 also recalculated its split after filtering the sample.
The revised method has not been scored on these releases.

No test fully passed its own rules. The most useful result is a monthly trend rule on index funds. Its worst fall was 11%, against 25% for holding the same average amount.

| Test | Passed? | Result |
|---|---|---|
| 1. AI reads the release, trade the next morning ([plan](PLAN.md)) | No | No clear gain over prices alone |
| 2. Same, two minutes after the filing ([plan](PLAN-FAST.md)) | Near miss | Gain of 0.060, range -0.001 to 0.116 |
| 3. Test 2 again on unseen releases ([plan](PLAN-CONFIRM.md)) | No | Gain of 0.021, range -0.018 to 0.054 |
| 4. Monthly trend rule, ten index funds ([plan](PLAN-FUNDS.md)) | Half | Smaller falls, but no clear gain in return for risk |
| 5. Weekly trend rule, eight large coins ([plan](PLAN-COINS.md)) | No | A bigger worst fall than holding less |

A gain is the rise in rank correlation between prediction and result, where 0 means no link. Every range is a 95% range.

This is a research project, not financial advice. No real money was traded.

## Tests 1 to 3: reading earnings releases

[Jev](https://docs.typesafe.ai) answers yes or no questions about a text with a probability. I asked it 21 questions about each of 13,154 US earnings releases from 2025 and 2026, such as "Does the company lower its own outlook?" A small model then predicted whether the stock would beat the S&P 500 fund SPY, with and without those answers. Training used the older releases and testing used the newer ones.

| Test | Releases tested | Prices only | Prices and Jev | Prices and Jev: best fifth minus worst, after costs |
|---|---|---|---|---|
| 1. Next morning, five days | 3,011 | 0.010 | 0.022 | -0.78% |
| 2. Two minutes after filing, to a close | 1,530 | 0.011 | 0.070 | -0.29% |
| 3. Same as 2, unseen releases | 3,557 | 0.045 | 0.065 | -0.62% |

Jev reads the news well. Across all releases in test 1, its direct guess had a 0.26 correlation with the price move when the news came out ([reaction.txt](reaction.txt)). I looked at this after the test, so it was not planned. Most of that move was over by the next morning.

Trading costs were the second problem. In test 2 the best fifth beat the worst by 1.84% before costs, and costs took about 2.1%. About half of the releases could not be traded at all two minutes after the filing, mostly because the gap between the buy and sell price was above 5%.

## How to read tests 4 and 5

The tables below and the summary above describe the original runs. The
"Hold less" comparison set its allocation using the trend rule's average
exposure over the entire test. That average was only available at the end.

The revised comparison averages exposure from the first signal through the
latest signal known before each trade. It starts with the first signal's
exposure. The full period average in `share_invested` is descriptive only.
This changes the comparison specified in the original plans. New runs write
`results-funds-expanding.json` and `results-coins-expanding.json` separately.

## Test 4: index funds

At each month end, the rule holds a fund only if its price is above its 10-month average. Mebane Faber published it in 2007, and I tuned nothing. The test runs from January 2007 to November 2026 with a 0.05% cost per trade.

| Plan | $10,000 became | Per year | Worst fall | Sharpe ratio |
|---|---|---|---|---|
| Trend rule | $25,500 | 4.8% | -10.8% | 0.56 |
| Hold less (same average amount invested) | $26,000 | 4.9% | -25.2% | 0.48 |
| Hold all ten funds | $34,100 | 6.4% | -36.2% | 0.48 |
| SPY only | $74,300 | 10.6% | -55.2% | 0.64 |

The Sharpe ratio is return per unit of risk. The rule's gain in it has a range of -0.25 to 0.34, so it could be luck. Holding SPY made far more money, with a much deeper fall.

## Test 5: large coins

The original simulation used a partial EOS bar for a Monday close and carried
its value into the next week. [Binance announced on May 14](https://www.binance.com/en-BH/support/announcement/detail/1e89a9ca957c4b0ca7502e60b993e201)
that EOS spot trading would end at 03:00 UTC on May 26, 2025. The revised
simulation assumes a sale at the last full UTC close on May 25, charges the
sale fee and keeps the proceeds in cash until Monday's rebalance. It does
not model conversion to Vaulta. Unexplained gaps in daily coin prices stop
the run.

This is the same idea with a 20-week average, on eight coins that were large at the start of 2019. It runs from January 2019 to December 2026 with a 0.2% cost per trade.

| Plan | $10,000 became | Per year | Worst fall | Sharpe ratio |
|---|---|---|---|---|
| Trend rule | $64,100 | 26.3% | -64.0% | 0.60 |
| Hold less (same average amount invested) | $37,200 | 18.0% | -45.8% | 0.53 |
| Hold all eight coins | $57,500 | 24.6% | -79.6% | 0.56 |
| Bitcoin only | $116,800 | 36.2% | -76.6% | 0.74 |

The rule's lead came before 2023. After that it returned 10.3% a year, against 12.4% for holding less.

## Limits

- Jev may have seen some releases, and what happened next, in its training. Only releases from after its training can rule that out.
- Tests 1 and 2 share releases. Tests 2 and 3 cover the same months.
- Yahoo had no prices for 4.5% of the releases. Some of those companies have probably closed or been bought, which can flatter results.
- The funds in test 4 all survived to today. The coins in test 5 were picked from memory of early 2019, not from a dated list.
- I tried Jev's questions on 20 releases before writing the first plan. I did not look at any returns then.
- In test 3, I left out 16 releases that overlapped the training period. I made that change before scoring, and the plan records it.
- The plans were committed before each result, but the commit dates come from my own computer.

## Revised evaluation for tests 1 to 3

The revised scorer records `prior_entry_days_v1` in each report. It uses the
original January 27, 2026 test boundary. Training trades must close before
that date. Tests 2 and 3 use the New York entry date from SEC acceptance time
plus two minutes. They reject quotes after entry or more than 15 minutes old.
The entry signal compares the quote midpoint with the last known close.
A split between those observations can distort the signal. Daily adjustment
factors enter only the outcome calculation.

Each entry day uses the 20th and 80th percentiles of scores from earlier test
days. The first five scores supply a minimum history. Until then the strategy
takes no positions. It also sits out ties at either cutoff. Each leg pays
its original cost. The weekly bootstrap resamples the positions as placed.
The number of positions on each side can differ.

Missing outcomes stay in the decision history. Training and rank correlation
use observed outcomes. A missing return on a selected position or an empty
leg makes the spread unavailable. The interval requires all draws to have
a valid spread. Reports include the number of valid draws and missing outcomes.

Existing samples still reflect the original price availability filters.
Rebuilding a sample can change its membership. Treat any rerun as exploratory
and keep the original plans and results for comparison.

## Run it

You need Python 3.12 and [uv](https://docs.astral.sh/uv/). Run the tests with `uv run pytest`.

Tests 4 and 5 need no keys and take under a minute:

```
mkdir -p data
uv run python funds.py
uv run python coins.py
```

Tests 1 to 3 need `SEC_CONTACT` (a name and email, as the SEC asks), `TYPESAFE_API_KEY`, and a free Alpaca key for tests 2 and 3. The downloads take about two hours, and Jev cost about $3.

| Test | Commands, in order |
|---|---|
| 1 | `releases.py`, `prices.py`, `download.py`, `read_jev.py`, `model.py`, `reaction.py` |
| 2 | `times.py`, `quotes.py`, `fast.py` |
| 3 | `confirm.py fetch`, `read_jev.py`, `confirm.py score` |

Use a separate working copy for later runs. The scoring scripts for tests 1 to 3 stop by default when a result file already exists.

The release texts and price data are not included, because I may not have the right to share them. New downloads can differ a little from mine, since Yahoo adjusts old prices over time.
