# BTC Ledger — Strategy

## The idea in one paragraph

Slow trend-following, one position per asset, small size, and a hard cap on
drawdown. The score is final BTC times (1 − worst drawdown), so a bot that
gains 5% and gives back 4% scores worse than one that gains 3% and gives back
1%. Everything below is built around that trade-off: enter only established
trends, exit as soon as the trend turns, and stop out entirely when equity
slips 3% below its peak.

## Signals

Each asset (ETH, SOL, RAY, quoted in BTC) keeps two exponential moving
averages of its closes: fast (span 12 candles = 3 hours) and slow (span 64
candles = 16 hours).

- **Buy** when the fast EMA is above the slow EMA by at least 0.1% and the
  latest close is above the fast EMA — an uptrend that is actually moving,
  not a flat crossover. Only when the bot holds none of that asset, and only
  after 64 closes of warm-up, so the slow EMA has converged before its
  signal means anything.
- **Sell** the whole position when the fast EMA falls below the slow EMA by
  0.5%, or the close falls 0.5% under the slow EMA. The exit threshold is
  wider than the entry's, so ordinary noise does not shake the bot out of a
  trend that is still intact.
- **Size:** every buy spends 30% of total holdings. Three assets can be held
  at once without overdrawing the BTC balance; a single asset never risks
  the whole stack on one trend.

## The bot's own ledger

The bot tracks its balance and positions exactly as the replay does: an
order fills at the asset's next candle open with the 0.3% fee, a sell is
capped at the position held, a buy is refused when its spend exceeds the
free BTC balance, and an order on an asset with no candle at the next step
never fills. That ledger gives the bot its estimate of total holdings E
(balance + positions at latest closes) and of the equity peak.

## Drawdown guard

When estimated equity falls 3% below its peak, every position is sold and no
new buy is taken for 24 steps (6 hours). After the cooldown, re-entry needs
an uptrend 0.5% strong instead of 0.1% for another 24 steps. The guard is
what keeps the worst drawdown shallow when a trend reverses hard: it trades
a few missed candles for never riding a collapse.

## What it does not do

- No leverage, no shorting, no martingale: every buy is a fixed 30% of
  holdings, every sell closes the whole position.
- No volume (the recordings carry none), no high/low (information only),
  no news, no cross-asset signals: each asset is judged on its own closes.
- No randomness and no wall-clock use: the same candles always give the
  same decisions, so the two graded runs match exactly.

## Practice-window result

Backtested on the kit's practice window (1–4 Dec 2026, 288 steps) with a
local replay of the ledger rules: final 1.0510 BTC, worst drawdown 1.97%,
score 1.0303 BTC, 11 filled trades. The practice window is only three days
and the final window is a different three days, so these numbers are a
sanity check that the bot trades sensibly — not a promise.
