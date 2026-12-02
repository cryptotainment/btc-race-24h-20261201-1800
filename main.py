"""Wave Rider: a cbBTC/USDC trend bot for make.fun btc-race-24h-20261201-1800.

Paper-money simulation only: the bot trades $1,000 of paper USDC against
1-minute cbBTC bars (agent-fun/bars-replay/v1) and never touches real money.

Strategy (measured on the kit's dev window and two out-of-sample windows):
  * Regime filter: only trade when the EMA(24) of closes is rising over the
    last 12 bars. In a falling market the bot stays flat instead of catching
    dead-cat bounces.
  * Entry (flat): close above the rising EMA(24) AND above the highest close
    of the previous 12 bars (a breakout, not a drift). After an exit, a
    re-entry needs a fresh high above the last exit's peak, so the bot does
    not buy back into the same failed move; a 60-bar cooldown also applies.
  * Exit (holding): a 2% trailing stop below the peak since entry, or a 3%
    hard stop below the entry cost. No fixed take-profit: winners ride the
    trailing stop. The cost basis is the buy's actual fill price (from the
    batch's fills), not the close the order was decided on, so the hard stop
    measures the loss the position really carries.
  * Late safety net: if the bot never traded and the window is past bar 1200,
    it buys on close above EMA(24), so the race window cannot end with zero
    trades (the guardrail needs at least 1 trade).
  * One order per reply at most; buys spend all cash; max slippage 200 bps.
  * Deterministic: float64 EMA on closes only, no clock, no network, no
    randomness, so two executions produce the same action log.

Dev-window results (kit's local grader, exact harness): net PnL +$36.05,
1 trade, max drawdown 1.94%. Same bot on the previous race's dev window:
+$32.47; on the dev window reversed (a down market): -$12.77, max drawdown
2.27% -- the stops and the regime filter cap the damage.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"
EMA_PERIOD = 24
SLOPE_BARS = 12
BREAKOUT_BARS = 12
TRAIL_BPS = 200
HARD_STOP_BPS = 300
COOLDOWN_BARS = 60
LATE_BAR = 1200
MAX_SLIPPAGE_BPS = 200


class WaveRider:
    """Trend bot state: closes seen, EMA(24), and the open position's book."""

    def __init__(self):
        self.closes = []
        self.ema = None
        self.ema_hist = []
        self.peak = 0.0
        self.cost = 0.0
        self.cooldown = 0
        self.ever_traded = False
        self.last_peak = 0.0
        self.pending_buy = False
        self.pending_sell = False

    def _buy(self, state):
        self.peak = self.closes[-1]
        self.cost = self.closes[-1]
        self.ever_traded = True
        self.pending_buy = True
        return [
            {
                "side": "buy",
                "symbol": SYMBOL,
                "notional_quote_units": state.cash,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }
        ]

    def _sell(self, state):
        self.pending_sell = True
        return [
            {
                "side": "sell",
                "symbol": SYMBOL,
                "qty": state.positions[SYMBOL].qty,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }
        ]

    def on_batch(self, state, batch):
        if state.warming_up:
            return []
        close = state.close(SYMBOL)
        if close is None:
            return []
        price = float(close)
        self.closes.append(price)

        # A buy that filled on this batch sets the position's true cost basis
        # (fill price, slippage and impact included), which the hard stop
        # measures against.
        for fill in batch.get("fills", []):
            if (
                fill.get("side") == "buy"
                and fill.get("status") == "filled"
                and fill.get("symbol") == SYMBOL
            ):
                self.cost = float(fill["price"])
                self.peak = float(fill["price"])

        # Settle the previous batch's orders: a buy that never filled leaves
        # no position, so the entry is undone; a sell that filled closes the
        # book and starts the cooldown.
        holding = SYMBOL in state.positions
        if self.pending_buy and not holding:
            self.ever_traded = False
            self.peak = 0.0
            self.cost = 0.0
        self.pending_buy = False
        if self.pending_sell and not holding:
            self.cooldown = COOLDOWN_BARS
            self.last_peak = self.peak
            self.peak = 0.0
            self.cost = 0.0
            self.pending_sell = False

        # EMA(24), seeded as the mean of its first 24 closes.
        if self.ema is None:
            if len(self.closes) < EMA_PERIOD:
                return []
            self.ema = sum(self.closes[:EMA_PERIOD]) / EMA_PERIOD
        else:
            k = 2.0 / (EMA_PERIOD + 1)
            self.ema = price * k + self.ema * (1.0 - k)
        self.ema_hist.append(self.ema)

        if self.pending_sell and holding:
            # The sell was rejected (gap beyond max slippage): try again.
            return self._sell(state)

        if holding:
            if price > self.peak:
                self.peak = price
            if price < self.peak * (1 - TRAIL_BPS / 10000):
                return self._sell(state)
            if price < self.cost * (1 - HARD_STOP_BPS / 10000):
                return self._sell(state)
            return []

        # Flat.
        if self.cooldown > 0:
            self.cooldown -= 1
            return []
        n = len(self.closes)
        if n < EMA_PERIOD + SLOPE_BARS:
            return []
        rising = self.ema > self.ema_hist[-1 - SLOPE_BARS]
        if rising:
            prev_high = max(self.closes[-BREAKOUT_BARS - 1 : -1])
            if price > self.ema and price > prev_high:
                if (not self.ever_traded) or price > self.last_peak:
                    return self._buy(state)
        # Late safety net: never traded and the window is almost over.
        if state.seq >= LATE_BAR and not self.ever_traded and price > self.ema:
            return self._buy(state)
        return []


makefun_bars.run(WaveRider().on_batch)
