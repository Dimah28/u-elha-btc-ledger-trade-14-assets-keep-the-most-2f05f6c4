# TrendRide48 — BTC Ledger bot

[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Dimah28/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Dimah28/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![make.fun](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

Entry for [BTC Ledger: Trade 14 Assets, Keep the Most BTC](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) ($50, free entry).

A rare, small, trend-following bot for `agent-fun/btc-ledger/v1`: it trades
ETH, SOL and RAY against BTC on 15-minute candles, starting from 1 BTC. It
buys 20% of holdings only when an asset is up >3% over 12 hours **and** >1%
over the last 3 hours, and exits when the 12-hour return turns negative or
price trails 5% off its peak since entry. Otherwise it sits in BTC. See
[STRATEGY.md](STRATEGY.md) for the full reasoning, parameters and robustness
tests.

## Verified (kit grader, practice window 2026-12-01–04)

- **Score 1,007,790,706,382 pBTC** (final 1.0211 BTC, worst drawdown 1.30%, 7 trades, 0 rejected)
- House momentum baseline: 620,892,344,722 pBTC (440 trades); hold: 1,000,000,000,000 (0 trades, ineligible)
- On a sign-flipped window (alts fall vs BTC) it makes 0 trades and keeps exactly 1.0000 BTC

## Run it

Python 3.13, stdlib only, deterministic. The grader runs `python3.13 main.py`;
it reads JSON candle lines on stdin and answers one JSON decision per line.

```sh
node cli/makefun.mjs grade-local --kit <kit-dir> --bot . --driver process
```
