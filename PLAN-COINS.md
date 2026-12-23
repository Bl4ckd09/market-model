# Slow crypto trend plan

Written on 24 December 2026, before these prices were downloaded for this test. It is the fifth idea tested in this project. With five tries, one can look good by luck.

**Question.** Does a slow trend rule on large coins lose less than holding them, and is that more than the effect of holding less?

**Coins.** BTC, ETH, XRP, EOS, XLM, LTC, TRX, ADA. These were among the largest coins at the start of 2019 and had a dollar (USDT) price on Binance by mid 2018. The list comes from memory of that time, not from later results. BCH and BSV were also large but have no unbroken Binance price. If a coin stops trading, it is sold at its last price and its share goes to the others.

**Rule.** At the end of each Sunday (UTC), compare each coin with the average of its last 20 Sunday closes, a common choice for Bitcoin. If above, hold it for the next week with an equal share of the money. If not, that share stays in cash and earns nothing. Trades happen at Monday's close.

**Period.** January 2019 to 20 December 2026, valued daily. **Cost.** 0.2% of every amount bought or sold.

**Compared with, same cost and trade days.** Hold all, reset weekly. Hold less: the same with only the trend rule's average share invested. Bitcoin only.

**The rule helps** only if both are true against "Hold less":
- its worst fall is smaller over the whole period and in each half (split at 31 December 2022)
- its Sharpe ratio is higher, with a 95% range above zero. The range redraws blocks of 6 months.

**Also reported, not used to choose:** averages of 10, 15 and 30 weeks, cost of 0.5%, the rule on Bitcoin alone, and each year.

**Known limits.** One market with a few big cycles. USDT is treated as a dollar. Exchange failure and tax are ignored. Daily closes hide falls within a day.
