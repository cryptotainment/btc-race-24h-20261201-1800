[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/cryptotainment/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/cryptotainment/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

# Wave Rider — a cbBTC/USDC trend bot for make.fun

Paper-money simulation only: the bot trades $1,000 of paper USDC against
1-minute cbBTC bars (`agent-fun/bars-replay/v1`) and never touches real money.

## Strategy

- **Regime filter:** only trade when the EMA(24) of closes is rising over the
  last 12 bars. In a falling market the bot stays flat instead of catching
  dead-cat bounces.
- **Entry (flat):** close above the rising EMA(24) AND above the highest close
  of the previous 12 bars (a breakout, not a drift). After an exit, a
  re-entry needs a fresh high above the last exit's peak, plus a 60-bar
  cooldown, so the bot does not buy back into the same failed move.
- **Exit (holding):** a 2% trailing stop below the peak since entry, or a 3%
  hard stop below the entry cost. No fixed take-profit: winners ride the
  trailing stop. The cost basis is the buy's actual fill price (from the
  batch's fills), not the close the order was decided on.
- **Late safety net:** if the bot never traded and the window is past bar
  1200, it buys on close above EMA(24), so the race window cannot end with
  zero trades (the guardrail needs at least 1 trade).
- One order per reply at most; buys spend all cash; max slippage 200 bps.
- Deterministic: float64 EMA on closes only, no clock, no network, no
  randomness.

## Results (kit's local grader, exact harness)

| Window | Net PnL | Trades | Max drawdown |
| --- | --- | --- | --- |
| Dev window (this race) | **+$36.05** | 1 | 1.94% |
| Previous race's dev window | +$32.47 | 1 | 1.98% |
| Dev window reversed (down market) | −$12.77 | 2 | 2.27% |
| Spliced window (regime change) | +$47.06 | 1 | 1.58% |
| Detrended dev window (sideways) | +$12.19 | 2 | 2.23% |

The dev gate needs net PnL above $0; this bot clears it with margin, and its
worst stress case (a fully reversed down market) loses only $12.77 with max
drawdown 2.27%, far under the 25% guardrail.

## Files

- `main.py` — the bot (Python 3.13, standard library only).
- `vendor/makefun_bars.py` — byte-for-byte copy of the kit's Python SDK shim.

## License

MIT — see `LICENSE`.
