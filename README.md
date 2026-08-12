# Data Verdict — MACD crossover

The backtest behind [Data Verdict](https://www.youtube.com/@DataVerdict) episode 1.

**Result: 123 parameter combinations tested. Zero beat buy & hold.**

| | Strategy | Buy & hold |
|---|---|---|
| CAGR | 3.47% | 10.63% |
| $10,000 became | $20,479 | $83,367 |
| Max drawdown | −25.4% | −55.4% |
| Trades | 223 | 1 |
| Time in market | 51% | 100% |
| Win rate | 44.8% | — |
| Profit factor | 1.42 | — |

Without any transaction costs the strategy still returns only 4.65% — less than half the
benchmark. Costs are not the problem. Sitting in cash half the time is.

## Run it yourself

Open the notebook in Colab — nothing to install, no account needed:

**`DataVerdict_Ep1_MACD.ipynb`**

Or locally:

```bash
pip install yfinance pandas numpy matplotlib
python test_engine.py      # 22 checks on the engine
python run_episode1.py     # reproduce every number in the video
python make_graphics.py    # regenerate the charts
```

## Files

| File | What it is |
|---|---|
| `dataverdict.py` | the engine — indicator, execution, costs, metrics, stress tests |
| `run_episode1.py` | full run for episode 1, prints every figure used in the video |
| `test_engine.py` | 22 tests on synthetic data, no network needed |
| `make_graphics.py` | regenerates every chart shown on screen |
| `DataVerdict_Ep1_MACD.ipynb` | the Colab notebook |

## Three rules this engine follows

**1. No look-ahead. Ever.**

The signal is computed on the close of bar `t-1`; the trade fills at the open of bar `t`.
In code that is one line:

```python
position = raw_signal.shift(1).fillna(0)
```

Delete the `.shift(1)` and the results become beautiful. This is the most common bug in
public backtests and it is invisible in a pretty equity curve.

Test `[2]` in `test_engine.py` checks this directly: it perturbs the close on bar `k` and
asserts that equity through bar `k` is unchanged.

**2. Every trade pays.**

Commission per share plus slippage in basis points, charged on entry and on exit.
Configured in `Costs`.

**3. The benchmark is always on screen.**

Every metric prints next to buy & hold. The verdict is chosen automatically from return
and drawdown — not by hand.

## On survivorship bias

This tests SPY, the index fund itself, not a basket of hand-picked tickers. Companies that
failed and left the index are already inside that price. Free data sources only know the
*current* constituents, which inflates any cross-sectional test — so this repo avoids the
problem instead of pretending to correct for it.

## Found a mistake?

Open an issue. Genuinely — a corrected result is a video of its own.

## Licence

MIT. Run it, break it, tell me what I got wrong.
