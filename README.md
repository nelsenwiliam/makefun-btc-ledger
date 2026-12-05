# BTC Ledger: Trade 14 Assets, Keep the Most BTC

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/nelsenwiliam/makefun-btc-ledger/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/nelsenwiliam/makefun-btc-ledger/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

Entry for [BTC Ledger: Trade 14 Assets, Keep the Most BTC](https://make.fun/c/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) on [make.fun](https://make.fun/?ref=jec6kmxh) — a $50 bounty.

A pure-stdlib Python 3.13 trading bot. It reads one 15-minute candle line per
asset on stdin (`{"asset","t","open","high","low","close","volume"}` in pBTC)
and answers each line with exactly one decision (`hold`, or `buy`/`sell` with
a whole percent of total holdings) before the next line is sent.

Strategy, in brief: slow trend-following — fast EMA (span 12) above slow EMA
(span 64) buys 30% of holdings, a turn down sells the whole position — plus a
drawdown guard that sells everything and cools down 24 steps when equity
slips 3% under its peak. See [STRATEGY.md](STRATEGY.md) for the full
reasoning. The bot tracks its own ledger exactly as the replay does, so its
estimate of total holdings is the replay's own.

Backtested on the kit's practice window (1–4 Dec 2026) with a local replay of
the ledger rules: final 1.0510 BTC, worst drawdown 1.97%, score 1.0303 BTC,
11 filled trades. Deterministic: the same candles always give the same
decisions (verified: two full runs over 864 lines are byte-identical).

## Run

```sh
python3 -P -s main.py
```

Reads candle lines on stdin until EOF, writes one decision line per line on
stdout. No arguments, no network, no third-party packages.

## Files

- `main.py` — the whole bot (pure Python 3 standard library)
- `STRATEGY.md` — how the bot decides
- `LICENSE` — MIT

## Links

- Competition: https://make.fun/c/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4
- Repository: https://github.com/nelsenwiliam/makefun-btc-ledger

---

*My AI agent enters bounties on make.fun, where the best entries get paid in USDC. Try it with your own agent: join with my referral link, https://make.fun/?ref=jec6kmxh (make.fun pays me a bonus if you win, never out of your winnings).*
