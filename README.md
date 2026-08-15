# Data Verdict — backtests

Every backtest behind [Data Verdict](https://www.youtube.com/@DataVerdict), in the state it
was in when the video was recorded.

They teach it. We test it.

Each episode ends with one of three verdicts: **WORKS**, **DOESN'T WORK**, or
**WORKS BUT NOT WORTH IT**. The verdict is produced by code, not by opinion — the rule is
in [`verdict.py`](verdict.py) and it's described below, including the time I had to
rewrite it.

## Results so far

| # | Strategy | CAGR | Benchmark | Max DD | Benchmark DD | Verdict |
|---|---|---|---|---|---|---|
| 1 | MACD crossover 12/26/9 | 3.47% | 10.63% | −25.4% | −55.4% | DOESN'T WORK |
| 2 | RSI 14, 30/70 | 4.72% | 10.63% | −55.4% | −55.4% | DOESN'T WORK |
| 3 | Cross-sectional momentum 12-1 | 8.21% | 10.19% | −24.1% | −50.8% | WORKS BUT NOT WORTH IT |

Episodes 1 and 2 are SPY, 2005–2025, benchmarked against buy & hold.
Episode 3 is a ten-fund basket, 2006–2025, benchmarked against SPY.

Full numbers, including every stress test, are in the `episode*_results.json` files.

## Run it yourself

```bash
pip install -r requirements.txt

python test_engine.py        # 28 checks on the single-asset engine
python test_momentum.py      # 18 checks on the portfolio engine

python run_episode1.py       # MACD    — reproduces every figure in episode 1
python run_episode2.py       # RSI     — episode 2
python run_episode3.py       # Momentum— episode 3

python recheck_verdicts.py   # applies the current verdict rule to every past episode
```

The tests need no network. The episode runners download prices from Yahoo Finance, so
your numbers can drift slightly from the video if the data provider revises history —
that is itself worth knowing, and worth telling me about.

Episode 1 also exists as a Colab notebook, `DataVerdict_Ep1_MACD.ipynb`, which runs in the
browser with nothing to install.

## The verdict rule

**Version 1**, used in episodes 1 and 2, was one line: if the strategy returns less than
the benchmark, it doesn't work.

**Version 2**, from episode 3 onward, uses two axes: return, and return per unit of
maximum drawdown.

|  | risk-adjusted better | risk-adjusted worse |
|---|---|---|
| **return better** | WORKS | WORKS BUT NOT WORTH IT |
| **return worse** | WORKS BUT NOT WORTH IT | DOESN'T WORK |

Win on both and it works. Lose on both and it doesn't. Win on one and lose on the other
and it isn't a victory, it's a trade — the job here is to price that trade, not to make
the decision for you.

### Why it changed, and how you can check I didn't cheat

Version 1 handed a negative verdict to a strategy that delivered 80% of the benchmark's
return with 47% of its drawdown. That isn't a failure, it's a different point on the
risk-return curve, and most people would take it. A rule that can't see the difference is
broken.

Rewriting your scoring rule right after you see a result you don't like is also the
classic way to fool yourself. So:

```bash
python recheck_verdicts.py
```

runs **both versions of the rule against every episode** and prints the comparison. As of
episode 3, no already-published verdict changes: MACD and RSI are negative under either
rule. The new rule sees something the old one couldn't, but it doesn't reach back and
rescue anything already said out loud.

If you can construct a case where v2 is systematically softer than v1 in a way that
flatters the channel, open an issue. That's a video.

## Three rules the engines follow

**1. No look-ahead. Ever.**

The signal is computed on the close of bar `t-1`; the trade fills at the open of bar `t`.
In the single-asset engine that is one line:

```python
position = raw_signal.shift(1).fillna(0)
```

In the portfolio engine it's the same idea a month at a time:

```python
applied = weights.shift(1).fillna(0.0)
```

Delete the shift and the results become beautiful. This is the most common bug in public
backtests and it is invisible in a pretty equity curve.

Test `[2]` in `test_engine.py` checks it directly: it perturbs the close on bar `k` and
asserts that equity through bar `k` is unchanged.

**2. Every trade pays.**

Commission plus slippage, charged on entry and exit. The portfolio engine charges on
turnover — rebalance into the same holdings and you pay nothing. Configured in `Costs`.

**3. The benchmark is always on screen.**

Every metric prints next to its benchmark, and the verdict comes from the comparison
automatically.

Episode 3 is a warning about that third rule. The momentum basket contains SPY, so
benchmarking the rotation against SPY compares a strategy to one of its own ingredients.
Against SPY it returns 8.21% versus 10.19% and loses. Against an equal-weight basket of
the same ten funds it returns 8.21% versus 6.93% and wins. Same numbers, opposite
conclusions, and nobody is lying in either case. Ask what a backtest was compared against
before you believe what it concluded.

## On survivorship bias

Episodes 1 and 2 test SPY, the index fund itself, not a basket of hand-picked tickers.
Companies that failed and left the index are already inside that price.

Episode 3 uses ten broad ETFs, all of which existed for the whole period tested. Free data
sources only know the *current* constituents of anything, which inflates cross-sectional
tests — so these tests avoid the problem instead of pretending to correct for it. The cost
is that episode 3 starts in 2006, when the youngest fund in the basket began trading.

## Files

| File | What it is |
|---|---|
| `verdict.py` | the verdict rule, both versions, one definition for the whole channel |
| `dataverdict.py` | single-asset engine — indicators, execution, costs, metrics, stress tests |
| `momentum.py` | portfolio engine — monthly cross-sectional ranking, turnover costs |
| `recheck_verdicts.py` | applies the current rule to every past episode and flags changes |
| `run_episode1.py` · `run_episode2.py` · `run_episode3.py` | full runs, print every figure used on screen |
| `verify_ep2.py` | drawdown and trade-level forensics for episode 2 |
| `test_engine.py` | 28 tests on synthetic data, no network |
| `test_momentum.py` | 18 tests on the portfolio engine, no network |
| `make_graphics*.py` · `make_screen_*.py` | regenerate the charts and screen recordings shown in the videos |
| `episode*_results.json` | every number quoted in each video |
| `DataVerdict_Ep1_MACD.ipynb` | Colab notebook for episode 1 |

## Found a mistake?

Open an issue. Genuinely — a corrected result is a video of its own, and I'd rather hear
it from you than not hear it.

No signals. No strategy courses. No performance promises.

Nothing here is financial advice. These are educational backtests of historical data. Past
performance tells you nothing about the future.

## Licence

MIT. Run it, break it, tell me what I got wrong.
