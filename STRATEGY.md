# STRATEGY.md — TrendRide48

## What the bot does

TrendRide48 trades ETH, SOL and RAY against BTC on 15-minute candles, starting
from 1 BTC. It is a **rare, small, trend-following** bot: it only buys an asset
whose BTC-quoted price is in a confirmed uptrend, buys the minimum size, and
exits as soon as the trend breaks. When nothing is trending it sits in BTC.

## Why this shape

The score is `final BTC × (1 − worst drawdown)`, so a trade must earn more than
the drawdown it can cause, and every trade pays a 0.3% fee and fills at the
*next* candle's open. On the practice window that kills frequent trading: the
house 1-candle momentum baseline makes 440 trades and scores 0.621 BTC, and
plain SMA-crossover trend bots score 0.77–0.95. Dip-buying is worse in reverse:
it catches falling knives (0.79–0.95 on a sign-flipped window). Buy-and-hold
scores 1.068 on practice but only 0.814 when the window is flipped — it is a
one-way bet on the practice window, not a strategy.

## The rules (all integer math, all in `main.py`)

Per asset, independently, from its own closes only:

- **Enter** (only if not holding, and before step 280 — an entry later than
  that cannot outrun its fee before the forced closing sale):
  - 12-hour return (48 candles) > **+3.00%**, **and**
  - 3-hour return (12 candles) > **+1.00%** at the same time.
  - The second condition is the point: it refuses entries where the 12-hour
    trend is strong but the last 3 hours already rolled over (buying the top).
- **Size:** buy **20%** of total holdings — the minimum trade size. With at
  most three assets the bot is never more than ~60% invested, so any single
  bad entry costs little and the drawdown stays shallow.
- **Exit** (sell 100% of the position) when either fires:
  - the 12-hour return turns negative, or
  - the close falls **5%** below the highest close since entry (trailing stop).
- **No exit target:** winners are left to run until the trend breaks; adding a
  take-profit (tested at +3%/+5%/+8%) did not improve any robustness metric.

## What the bot tracks (it never sees its balance)

The replay sends candles only, so the bot rebuilds its books from its own
decisions: an order decided on a line fills at the open of that asset's next
candle (the next line closing exactly 15 minutes later) with the 0.3% fee; a
gap or the last step means it never filled. Total holdings E is the tracked
BTC balance plus every position at its latest close, which is what the 20% /
100% sizes are taken of. All arithmetic is exact Python integers — no floats,
no randomness, no clock — so two runs answer byte-identically.

## Verified numbers (kit grader, practice window 2026-12-01–04)

`node cli/makefun.mjs grade-local --kit . --bot <repo> --driver process`:

| entry | score (pBTC) | final BTC | worst drawdown | trades |
|---|---|---|---|---|
| **TrendRide48 (this bot)** | **1,007,790,706,382** | 1.0211 | 1.30% | 7 |
| hold (house baseline) | 1,000,000,000,000 | 1.0000 | 0% | 0 (ineligible) |
| momentum (house baseline) | 620,892,344,722 | 0.7880 | 21.20% | 440 |
| buy-and-hold ETH (simulator*) | 1,068,200,000,000 | 1.0879 | 1.81% | 1 |

\* Simulator is a bit-exact replica of the harness engine (`sim/btc-ledger/
ledger.ts`): it reproduces the momentum baseline's grade-local score, final,
drawdown and trade count exactly, so simulator-only rows are trustworthy.

## Robustness (why these parameters, not the practice-maximum)

The final window (2026-12-11–14) does not exist yet, so the parameters were
chosen in the middle of a flat plateau, not at a peak. Sensitivity on the
practice window, a sign-flipped window (same candles, every asset's returns
mirrored — the "BTC rallies, alts fall" case), and 10 block-bootstrapped
windows (6-hour blocks reshuffled):

- Lookback 24 / 36 / 48 / 60 / 72 candles: practice 1.009–1.013, flipped
  0.976–1.000. **48 chosen** (12 hours — the middle).
- Entry threshold +2.50% / +3.00% / +3.50%: practice 1.006–1.022, flipped
  0.960–1.000. **+3.00% chosen** (middle).
- Trailing stop 3% / 5% / 10% / none: practice identical (1.008), flipped
  identical (1.000) — the 12-hour-return exit does the work. **5% kept** as
  a safety net against a gap down.
- Size 20% / 25% / 33%: practice 1.008 / 1.015 / 1.020, flipped 1.000 /
  0.994 / 0.992, bootstrapped mean 0.883 / 0.855 / 0.814. **20% chosen**:
  it gives up ~1% of practice upside for the best worst case on every
  stress window.
- **Chosen config on the flipped window: score exactly 1.0000 with 0 trades**
  — when alts fall against BTC the two-timeframe filter keeps the bot fully
  in BTC instead of donating fees and drawdown.

## Practice-window trades (7)

RAY bought step 75, sold 90; RAY bought 145, sold 170; RAY bought 231 and
ETH 237 and SOL 247, all held to the forced closing sale — i.e. the bot rode
the end-of-window rally and did not churn.
