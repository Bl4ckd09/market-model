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
