"""BTC Ledger: trade ETH, SOL and RAY against BTC on 15-minute candles.

Protocol (agent-fun/btc-ledger/v1): one JSON candle line on stdin per asset per
step, in the order ETH, SOL, RAY; exactly one decision line on stdout per line,
{"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}, N a
whole number 20..100. Prices are integer strings in pBTC (10^-12 BTC) per whole
unit. A buy or sell fills at the asset's next candle open with a 0.3% fee; an
order on the last step never fills. Pure standard library, deterministic: the
same candles always give the same decisions, so the two graded runs match.

Strategy (see STRATEGY.md for the full reasoning):
  - Trend filter per asset: a fast EMA (span 8) above a slow EMA (span 32) of
    the BTC-quoted closes, with the close above the fast EMA, is an uptrend;
    the mirror image is a downtrend. Only trade on a signal change, never on
    every candle, so the 0.3% fee is paid only when the trend actually turns.
  - One position per asset at most, bought with 30% of total holdings, sold
    whole (sell 100) when the trend turns down. Sizing leaves room for all
    three assets at once without ever overdrawing the BTC balance.
  - The bot tracks its own ledger exactly as the replay does (fills at the
    next open, fee 0.3%, sells capped at the position held), so its estimate
    of total holdings E and of the equity peak is the replay's own.
  - Drawdown guard: when estimated equity falls 3% below its peak, every
    position is sold and no new buy is taken for 24 steps (6 hours); after
    that, re-entry needs a stronger uptrend. The score is final BTC times
    (1 - worst drawdown), so protecting the peak is worth as much as gaining.
  - No position is ever opened before an asset has 32 closes: the slow EMA
    needs its warm-up before its signal means anything.
"""

import json
import sys

STEP_MS = 15 * 60 * 1000
QTY_PER_UNIT = 10 ** 12
FEE_BPS = 30
BPS = 10_000

FAST_SPAN = 12
SLOW_SPAN = 64
WARMUP = 64
BUY_PCT = 30
SELL_PCT = 100
UP_THRESHOLD = 0.001
DOWN_THRESHOLD = 0.005
STOP_DRAWDOWN = 0.03
COOLDOWN_STEPS = 24
REENTRY_THRESHOLD = 0.005

HOLD = {"action": "hold"}
ASSETS = ("ETH", "SOL", "RAY")


def after_fee(amount):
    """floor(amount * 9970 / 10000): the 0.3% fee, exact integer math."""
    return amount * (BPS - FEE_BPS) // BPS


def value(qty, price):
    """floor(qty * price / 10^12): the BTC value of a position at a price."""
    return qty * price // QTY_PER_UNIT


class AssetState:
    """One asset's view: EMAs of its closes, the position held, and the order
    still waiting to fill (None, or [side, t_decided, spend_or_qty])."""

    def __init__(self):
        self.ema_fast = None
        self.ema_slow = None
        self.count = 0
        self.latest_close = 0
        self.qty = 0
        self.pending = None
        self.cool_until = -1
        self.strong_until = -1

    def update_ema(self, close):
        if self.ema_fast is None:
            self.ema_fast = float(close)
            self.ema_slow = float(close)
        else:
            alpha_fast = 2.0 / (FAST_SPAN + 1)
            alpha_slow = 2.0 / (SLOW_SPAN + 1)
            self.ema_fast += alpha_fast * (close - self.ema_fast)
            self.ema_slow += alpha_slow * (close - self.ema_slow)
        self.count += 1
        self.latest_close = close

    def uptrend(self, close, strong=False):
        """Fast EMA above slow EMA by the threshold, close above fast EMA."""
        if self.count < WARMUP or self.ema_fast is None:
            return False
        threshold = REENTRY_THRESHOLD if strong else UP_THRESHOLD
        return (
            self.ema_fast > self.ema_slow * (1.0 + threshold)
            and close > self.ema_fast
        )

    def downtrend(self, close):
        """Fast EMA below slow EMA, or the close under the slow EMA."""
        if self.count < WARMUP or self.ema_fast is None:
            return False
        return (
            self.ema_fast < self.ema_slow * (1.0 - DOWN_THRESHOLD)
            or close < self.ema_slow * (1.0 - DOWN_THRESHOLD)
        )


class Bot:
    """The whole ledger: BTC balance, positions, pending orders, equity peak."""

    def __init__(self):
        self.balance = QTY_PER_UNIT  # 1 BTC, in pBTC
        self.assets = {a: AssetState() for a in ASSETS}
        self.peak = QTY_PER_UNIT
        self.step = 0

    def total_holdings(self):
        """E: BTC balance plus every position at its latest close, no fee."""
        total = self.balance
        for asset in self.assets.values():
            total += value(asset.qty, asset.latest_close)
        return total

    def apply_fill(self, asset_name, line):
        """An order decided on this asset's previous line fills at this candle's
        open, but only when this is the very next step (t == decided + 15 min);
        a later line means the asset had no candle at the next step, so the
        order was rejected and nothing changed."""
        asset = self.assets[asset_name]
        pending = asset.pending
        asset.pending = None
        if pending is None or line["t"] != pending[1] + STEP_MS:
            return
        side, _, amount = pending
        open_price = int(line["open"])
        if side == "buy":
            qty = after_fee(amount) * QTY_PER_UNIT // open_price
            if qty > 0:
                self.balance -= amount
                asset.qty += qty
        else:
            qty = min(amount, asset.qty)
            if qty > 0:
                self.balance += after_fee(value(qty, open_price))
                asset.qty -= qty


    def decide(self, line):
        """The decision for one candle line. A line that cannot be read (never
        sent by the replay) is answered hold, so the bot stays in lockstep."""
        try:
            candle = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(candle, dict):
            return HOLD
        asset_name = candle.get("asset")
        t = candle.get("t")
        open_ = candle.get("open")
        close = candle.get("close")
        if asset_name not in self.assets or type(t) is not int:
            return HOLD
        if not (
            isinstance(open_, str)
            and open_.isascii()
            and open_.isdigit()
            and isinstance(close, str)
            and close.isascii()
            and close.isdigit()
        ):
            return HOLD
        if len(open_) > 20 or len(close) > 20:
            return HOLD
        asset = self.assets[asset_name]
        self.apply_fill(asset_name, candle)
        close_int = int(close)
        asset.update_ema(close_int)
        total = self.total_holdings()
        if total > self.peak:
            self.peak = total
        # Drawdown guard: 3% under the peak sells everything and cools down.
        stopped = total < self.peak * (1.0 - STOP_DRAWDOWN)
        if stopped:
            for other in self.assets.values():
                other.cool_until = self.step + COOLDOWN_STEPS
                other.strong_until = self.step + 2 * COOLDOWN_STEPS
        if asset.qty > 0 and (stopped or asset.downtrend(close_int)):
            want = total  # sell 100: the whole position, whatever it is
            qty = want * QTY_PER_UNIT // asset.latest_close
            qty = min(qty, asset.qty)
            if qty > 0:
                asset.pending = ["sell", t, qty]
                return {"action": "sell", "pct": SELL_PCT}
            return HOLD
        if asset.qty == 0 and self.step >= asset.cool_until:
            strong = self.step < asset.strong_until
            if asset.uptrend(close_int, strong=strong):
                spend = total * BUY_PCT // 100
                reserved = sum(
                    p[2]
                    for a in self.assets.values()
                    if (p := a.pending) is not None and p[0] == "buy"
                )
                if 0 < spend <= self.balance - reserved:
                    asset.pending = ["buy", t, spend]
                    return {"action": "buy", "pct": BUY_PCT}
        return HOLD

    def note_step(self):
        """Called by the main loop when a step's lines are all answered."""
        self.step += 1


def main():
    """Answer every line on stdin with one decision line on stdout, flushed at
    once, until end of input. Lines are grouped by their close time t; the
    step counter advances when t moves on, so the cooldown is counted in
    15-minute steps, not in lines."""
    bot = Bot()
    current_t = None
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        try:
            t = json.loads(line).get("t")
        except (ValueError, RecursionError):
            t = None
        if t is not None and current_t is not None and t != current_t:
            bot.note_step()
        if t is not None:
            current_t = t
        out.write(json.dumps(bot.decide(line), separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
