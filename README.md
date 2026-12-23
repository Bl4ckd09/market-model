# market-model

Does Jev's reading of an earnings release help predict the stock over the next five trading days? The plan was fixed first, in `PLAN.md`.

**Answer: no clear help.** 5,997 US releases, trained on January 2025 to January 2026, tested once on 3,011 releases from 27 January to 11 December 2026.

| Model | Rank correlation (95% range) | Top fifth minus bottom fifth, after costs |
|---|---|---|
| Prices only | 0.010 (-0.038 to 0.055) | -0.84% |
| Prices and word counts | -0.059 (-0.094 to -0.023) | -1.51% |
| Prices and Jev | 0.022 (-0.019 to 0.054) | -0.78% |
| Jev's direct guess | 0.018 (-0.039 to 0.068) | +0.01% |

Jev added 0.012 to prices alone (-0.018 to 0.043). The plan needed a range above zero.

After the test, `reaction.py` compared Jev's answers with the price move on the news itself (`reaction.txt`). They match it: 0.26 for the direct guess, 0.18 for a better margin. So Jev reads the releases, but most of the move is over by the next day's open. This part was not in the plan.

Run order: `releases.py`, `prices.py`, `download.py`, `read_jev.py`, `model.py`, `reaction.py`. `data/` is not in git.

## Faster test: two minutes after the filing

The plan is in `PLAN-FAST.md`. Entry is the quote two minutes after SEC acceptance, exit is the first close at least an hour later. Of 6,000 releases, 3,050 could be traded. 2,035 had a spread above 5% and 851 had no usable quote. Tested once on 1,530 releases.

| Model | Rank correlation (95% range) | Top fifth minus bottom fifth, after costs |
|---|---|---|
| Prices only | 0.011 (-0.042 to 0.072) | -2.66% |
| Prices and Jev | 0.070 (0.008 to 0.127) | -0.29% |
| Jev's direct guess | 0.065 (0.011 to 0.110) | -0.37% |

Jev added 0.060 to prices alone (-0.001 to 0.116). That just misses the plan's rule, a range above zero. Costs remove the gain. These releases were already used in the first test, so this is a hint to check on unseen releases and not a finding.

## Confirmation on unseen releases

The plan is in `PLAN-CONFIRM.md`. Both two-minute models were kept as they were and scored once on 3,557 tradable releases from 28 January to 11 December 2026 that were not in the first sample.

| Model | Rank correlation (95% range) | Top fifth minus bottom fifth, after costs |
|---|---|---|
| Prices only | 0.045 (0.011 to 0.078) | -1.03% |
| Prices and Jev | 0.065 (0.026 to 0.101) | -0.62% |
| Jev's direct guess | 0.066 (0.023 to 0.100) | +0.27% (-1.07% to +1.26%) |

Jev added 0.021 to prices alone (-0.018 to 0.054). **The near miss was not confirmed.** Jev's answers do have a weak link with the next move, about 0.065 in both two-minute tests. It is not clearly more than prices already give, and no model shows a clear profit after costs. The months are the same as in the first test, and Jev may remember some of the releases.

## Index fund trend rule

The plan is in `PLAN-FUNDS.md`. Ten funds, one decision a month, January 2007 to November 2026, 0.05% cost per trade. The rule was published in 2007 and nothing was tuned.

| Plan | Yearly return | Worst fall | Return per unit of risk (Sharpe) |
|---|---|---|---|
| Trend rule | 4.8% | -10.8% | 0.56 |
| Hold less (same average amount invested, 67%) | 4.9% | -25.2% | 0.48 |
| Hold all ten | 6.4% | -36.2% | 0.48 |
| SPY only | 10.6% | -55.2% | 0.64 |

The rule fell less than "Hold less" over the whole period and in both halves. Its Sharpe gain has a 95% range of -0.25 to 0.34, so the second condition in the plan was not met and the rule does not pass. Averages of 6, 8 and 12 months give similar numbers. The worst falls come from very few crashes. SPY was picked knowing how well US stocks did.

## Slow crypto trend rule

The plan is in `PLAN-COINS.md`. Eight coins that were large at the start of 2019, one decision a week, 7 January 2019 to 20 December 2026, 0.2% cost per trade.

| Plan | $10,000 became | Yearly return | Worst fall | Sharpe |
|---|---|---|---|---|
| Trend rule | $64,100 | 26.3% | -64.0% | 0.60 |
| Hold less (same average amount invested, 47%) | $37,200 | 18.0% | -45.8% | 0.53 |
| Hold all eight | $57,500 | 24.6% | -79.6% | 0.56 |
| Bitcoin only | $116,800 | 36.2% | -76.6% | 0.74 |

**It fails both conditions.** Its worst fall was larger than "Hold less", and the 95% range of its Sharpe gain is -0.24 to 0.33. Its lead came from 2019 to 2022. From 2023 on it returned 10.3% a year against 12.4% for "Hold less". The rule on Bitcoin alone fell 52.5% instead of 76.6% for a similar gain, but that was a side result and not the planned test.

## Count of ideas tried

1. Jev, five days after a release: no clear gain.
2. Jev, two minutes after a release: near miss.
3. The same on unseen releases: not confirmed.
4. Trend rule on index funds: smaller falls, no clear gain in return for risk.
5. Trend rule on large coins: fails.
