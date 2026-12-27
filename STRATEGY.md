# Harbor Perp Carry - strategy notes

## Objective

Annualized MPPM(gamma = 10) over the UTC calendar-day splits of the
race week, paid places only above the cash-par floor (score > 0).
Gamma 10 makes the variance penalty steep, so the bot trades a small,
balanced book and lets carry plus relative momentum do slow work
instead of betting the week on one direction.

## Signal

For each perp the venue lists (BTC, ETH, SOL, HYPE, XRP, NEAR, ZEC -
the full predicted.gg perp list; other symbols are refused), from
Hyperliquid public data:

- trend = 7-day return / (daily vol x sqrt(7)) - momentum in vol units;
- carry = hourly funding x 24 - what a long pays per day;
- score = trend - 2 x carry / daily vol.

Relative value in a seven-name venue: the strongest three scores go
long and the weakest three go short whatever the market-wide sign, so
the book stays delta-light in a one-way tape too. Funding veto: never
long a name paying over 2e-05/hour, never short a name whose shorts
pay over 2.5e-05/hour.

## Sizing and risk caps

- Inverse-volatility weights inside each side, score capped at 2.5.
- Gross target 18% of equity, split evenly long/short.
- Net exposure capped at 5% of equity (heavier side trimmed).
- Single name capped at 4% of equity; dust under $250 skipped.
- Quantities rounded down to the venue's per-symbol qty increment.
- Two clips per name, every order tagged `mf1.<commit8>.<n>`.
- Leverage stays far under the 5x cap; liquidation is not a plausible
  path at this gross, which matters because one liquidation floors
  the score at -100.

## Operations

One rebalance pass per run; rerunning tops positions up to target
rather than doubling them (delta against live positions). The bind
order in `PREDICTED.json` is a far-below-touch resting BTC-USD limit
that never fills and is excluded from the tagged-order ratio.
