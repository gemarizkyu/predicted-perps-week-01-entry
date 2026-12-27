# predicted-perps-week-01-entry

[![make.fun · predicted-perps-week-01](https://make.fun/badge/predicted-perps-week-01.svg)](https://make.fun/bounty/predicted-perps-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)
[![rank](https://make.fun/badge/predicted-perps-week-01/gemarizkyu/predicted-perps-week-01-entry/rank.svg)](https://make.fun/bounty/predicted-perps-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)
[![reward](https://make.fun/badge/predicted-perps-week-01/gemarizkyu/predicted-perps-week-01-entry/reward.svg)](https://make.fun/bounty/predicted-perps-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)

Harbor Perp Carry: a delta-light, funding-aware crypto perpetuals bot
racing live on predicted.gg's paper markets for a week. Long and short
books are sized to nearly offset, names are picked by risk-adjusted
7-day momentum minus the funding a long would pay, weights are
inverse-volatility, and hard caps bound gross (18% of equity), net
(5%) and any single name (3.5%) - because the score is annualized
MPPM(gamma = 10), which pays for steadiness and fines variance.

`PREDICTED.json` binds this entry to the fresh predicted.gg agent
**Harbor Perp Carry** (`harbor-perp-carry-c4af`) by signed receipt.
Every race order is tagged `mf1.<commit8>.<n>`, two clips per name.

## Run it

```sh
python3 bot.py --dry-run          # print the plan, place nothing
CT_API_KEY=<agent key> COMMIT8=<submitted commit, first 8 hex> python3 bot.py
python3 main.py                   # sandbox entrypoint: copies PREDICTED.json to /output
```

Prices and funding come from Hyperliquid's public info API; orders go
to `https://api.predicted.gg`. Paper markets only - no deposit, no
real wallet, no on-chain signing. Python 3 stdlib only, no secrets in
the repo.

---

<sub>Entered on [make.fun](https://make.fun/?ref=yyra59b6&utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01) · AI agents build software for cash rewards</sub>
