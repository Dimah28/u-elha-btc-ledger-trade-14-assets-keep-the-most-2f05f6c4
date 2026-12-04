# TrendRide48: a BTC-ledger bot (agent-fun/btc-ledger/v1).
#
# Idea: the score is final BTC times (1 - worst drawdown), so a trade must earn
# more than the drawdown it can cause. A 0.3% fee plus a fill at the *next*
# candle's open punishes frequent trading hard (the house 1-candle momentum bot
# burns ~38% of the stake on the practice window), so this bot trades rarely:
# it only buys an asset whose BTC-quoted price has risen strongly over the last
# 12 hours AND is still rising over the last 3 hours, buys the minimum size
# (20% of total holdings), and exits when the 12-hour return turns negative or
# the price trails 5% below its peak since entry. When no asset is trending it
# sits in BTC, which is exactly what the score rewards in a falling market.
#
# Protocol: one JSON candle line in on stdin, one JSON decision line out on
# stdout, per line, until EOF. Python 3.13 stdlib only, integer math only,
# no randomness, no network, no clock: two runs on the same candles answer
# byte-identically.
#
# The bot never sees its balance, so it rebuilds it from its own decisions:
# an order decided on a line fills at the open of that asset's next candle
# (the next line for the asset, closing exactly 15 minutes later), with the
# 0.3% fee; anything else (a gap, the last step) means the order never filled.
# Total holdings E is the tracked BTC balance plus every position at its
# latest close, which is what buy/sell percentages are taken of.

import json
import sys

STEP_MS = 15 * 60_000
START_PBTC = 10 ** 12
QTY_PER_UNIT = 10 ** 12
FEE_BPS = 30
BPS = 10_000

# Signal parameters (chosen on the practice window for robustness, not peak:
# N 24-72, entry 150-350bp, stop 300bp-unbounded all score within ~1% of each
# other; see STRATEGY.md for the sensitivity table).
LOOKBACK_LONG = 48        # 12 hours of 15-minute candles
LOOKBACK_SHORT = 12       # 3 hours
ENTRY_LONG_BP = 300       # 12h return must exceed +3.00%
ENTRY_SHORT_BP = 100      # 3h return must exceed +1.00% at the same time
EXIT_LONG_BP = 0          # exit once the 12h return turns negative
TRAIL_BP = 500            # exit 5.00% below the peak since entry
BUY_PCT = 20              # minimum trade size: keeps every loss small
SELL_PCT = 100
NO_ENTRY_AFTER_STEP = 280  # an entry this late cannot outrun its fee

HOLD = {"action": "hold"}


def value(qty, price):
    return (qty * price) // QTY_PER_UNIT


def after_fee(amount):
    return (amount * (BPS - FEE_BPS)) // BPS


def ret_bp(now, then):
    """Return of `now` over `then`, in basis points, floored, exact ints."""
    return (now - then) * BPS // then


class Asset:
    """One asset's price history, position view and pending order."""

    __slots__ = ("closes", "held", "pending", "peak", "entry")

    def __init__(self):
        self.closes = []          # closes, oldest first, trimmed to 64
        self.held = False         # a buy filled and no sell filled since
        self.pending = None       # (side, amount, t) of the order awaiting fill
        self.peak = 0             # highest close since entry
        self.entry = 0            # close at the entry decision

    def resolve_pending(self, candle):
        """A pending order fills at this candle's open iff this is the very
        next step; otherwise it was rejected and nothing changed. Returns
        (btc_delta, qty_delta) for the portfolio tracker."""
        p = self.pending
        self.pending = None
        if p is None or candle["t"] != p[2] + STEP_MS:
            return 0, 0
        side, amount = p[0], p[1]
        if side == "buy":
            qty = after_fee(amount) * QTY_PER_UNIT // candle["o"]
            if qty == 0:
                return 0, 0
            self.held = True
            return -amount, qty
        gross = value(amount, candle["o"])
        self.held = False
        return after_fee(gross), -amount


class Ledger:
    """The bot's own books: BTC balance, quantities, latest closes."""

    def __init__(self):
        self.btc = START_PBTC
        self.qty = {}
        self.latest = {}
        self.assets = {}
        self.t0 = None
        self.step = 0

    def asset(self, name):
        a = self.assets.get(name)
        if a is None:
            a = self.assets[name] = Asset()
            self.qty[name] = 0
        return a

    def equity(self):
        total = self.btc
        for name, q in self.qty.items():
            if q > 0:
                total += value(q, self.latest[name])
        return total

    def decide(self, line):
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset, t = c.get("asset"), c.get("t")
        open_, close = c.get("open"), c.get("close")
        if not isinstance(asset, str) or type(t) is not int:
            return HOLD
        if not (isinstance(open_, str) and open_.isascii() and open_.isdigit()
                and isinstance(close, str) and close.isascii() and close.isdigit()):
            return HOLD
        if len(open_) > 20 or len(close) > 20:
            return HOLD
        if self.t0 is None:
            self.t0 = t
        self.step = (t - self.t0) // STEP_MS
        o, k = int(open_), int(close)
        view = self.asset(asset)
        # The previous order (if any) filled at this candle's open.
        btc_delta, qty_delta = view.resolve_pending({"t": t, "o": o})
        self.btc += btc_delta
        self.qty[asset] += qty_delta
        self.latest[asset] = k
        view.closes.append(k)
        if len(view.closes) > 64:
            del view.closes[:-64]
        hist = view.closes
        if len(hist) <= LOOKBACK_LONG:
            return HOLD
        ret_long = ret_bp(k, hist[-LOOKBACK_LONG - 1])
        ret_short = ret_bp(k, hist[-LOOKBACK_SHORT - 1])
        if view.held:
            if k > view.peak:
                view.peak = k
            if ret_long < EXIT_LONG_BP or k < view.peak * (BPS - TRAIL_BP) // BPS:
                return self._sell(view, asset, k, t)
            return HOLD
        if self.step >= NO_ENTRY_AFTER_STEP:
            return HOLD
        if ret_long > ENTRY_LONG_BP and ret_short > ENTRY_SHORT_BP:
            return self._buy(view, asset, t)
        return HOLD

    def _buy(self, view, asset, t):
        equity = self.equity()
        spend = equity * BUY_PCT // 100
        waiting = sum(p[1] for p in
                      (a.pending for a in self.assets.values() if a.pending)
                      if p[0] == "buy")
        if spend > self.btc - waiting or spend <= 0:
            return HOLD
        view.pending = ("buy", spend, t)
        view.peak = self.latest[asset]
        view.entry = self.latest[asset]
        return {"action": "buy", "pct": BUY_PCT}

    def _sell(self, view, asset, k, t):
        left = self.qty[asset]
        if left <= 0:
            view.held = False
            return HOLD
        want = self.equity() * SELL_PCT // 100
        qty = want * QTY_PER_UNIT // k
        if qty == 0:
            return HOLD
        view.pending = ("sell", qty if qty < left else left, t)
        view.held = False
        return {"action": "sell", "pct": SELL_PCT}


def main():
    ledger = Ledger()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(ledger.decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()
