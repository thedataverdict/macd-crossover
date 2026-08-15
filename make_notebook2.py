"""
Data Verdict — сборка Colab-ноутбука для выпуска 2 (RSI).

    python make_notebook2.py

Ноутбук собирается ИЗ ИСХОДНИКОВ, а не пишется руками. В выпуске 1 движок был
скопирован в ячейку вручную — при первой же правке dataverdict.py ноутбук начал бы
показывать не тот код, который лежит в репозитории. Здесь verdict.py и dataverdict.py
вшиваются автоматически, так что «это ровно тот код, что в видео» остаётся правдой.

Результат: DataVerdict_Ep2_RSI.ipynb
"""
from __future__ import annotations

import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "DataVerdict_Ep2_RSI.ipynb")


def src(name: str) -> str:
    return open(os.path.join(HERE, name), encoding="utf-8").read()


def strip_import(code: str) -> str:
    """Убираем импорт verdict — в ноутбуке он уже вклеен выше, отдельного файла нет."""
    return re.sub(r"^import verdict as verdict_rule\n", "", code, flags=re.M)


def md(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip().splitlines(True)}


def code(text: str) -> dict:
    return {"cell_type": "code", "execution_count": None, "metadata": {},
            "outputs": [], "source": text.strip().splitlines(True)}


CELLS = [
    md("""
# Data Verdict — Episode 2: RSI 14, 30/70

**Run all cells.** Nothing to install locally, no account needed.

This is the exact code behind the video. If you get a different answer than I did,
tell me — especially if I got something wrong. That's a video of its own.

Video: https://www.youtube.com/@DataVerdict
Repo: https://github.com/thedataverdict/backtests
"""),
    code("!pip -q install yfinance"),

    md("""
## The verdict rule

Two axes: return, and return per unit of drawdown. Win on both — works. Lose on both —
doesn't work. Win on one and lose on the other — that's a trade, not a victory.

This rule was rewritten in episode 3. `recheck_verdicts.py` in the repo proves it doesn't
change any verdict already published, including this one.
"""),
    code(src("verdict.py")),

    md("""
## The engine

Read it. Change it. Break it.

The line that matters is `position = raw_signal.shift(1)` — the signal is computed on the
close of one bar and the trade fills at the open of the next. Delete the shift and the
results become beautiful and worthless.
"""),
    code(strip_import(src("dataverdict.py"))),

    md("## Load the data"),
    code('''
import warnings, numpy as np, pandas as pd, yfinance as yf
warnings.filterwarnings("ignore")

TICKER = "SPY"
START, END = "2005-01-01", "2025-12-31"

raw = yf.download(TICKER, start=START, end=END, auto_adjust=True, progress=False)
if isinstance(raw.columns, pd.MultiIndex):
    raw.columns = raw.columns.get_level_values(0)
df = raw.rename(columns=str.lower)[["open", "high", "low", "close"]].dropna()

print(f"{len(df):,} trading days, {df.index[0].date()} to {df.index[-1].date()}")
'''),

    md("""
## 1. The main test

First without costs, then with. In episode 1 costs were the thing everyone blamed.
Here they take one tenth of one percentage point — with nineteen trades they can't
take more than that. So whatever goes wrong, it isn't the commissions.
"""),
    code('''
COSTS = Costs(commission_per_share=0.005, slippage_bps=5.0)
P = RsiParams(period=14, oversold=30, overbought=70)

free = run_single(df, p=P, costs=Costs(0, 0), signal_fn=lambda c: rsi_signal(c, P), name="RSI - no costs")
paid = run_single(df, p=P, costs=COSTS,       signal_fn=lambda c: rsi_signal(c, P), name="RSI - with costs")

print(report(free))
print()
print(report(paid))
print(f"\\nCosts cost: {(free.stats['cagr'] - paid.stats['cagr'])*100:.2f} pp/yr")
'''),

    md("""
## 2. How often does the signal even fire?

The number that surprised me most. You're told to wait for RSI below 30.
Here is how much of the time that condition is actually true.
"""),
    code('''
r = rsi(df["close"], P.period)
below, above = (r < P.oversold), (r > P.overbought)

print(f"RSI below {P.oversold}: {below.sum():,} days of {len(r):,}  ({below.mean():.2%})")
print(f"RSI above {P.overbought}: {above.sum():,} days of {len(r):,}  ({above.mean():.2%})")
'''),

    md("## 3. Equity curve"),
    code('''
import matplotlib.pyplot as plt
plt.rcParams.update({"figure.facecolor": "#0D1117", "axes.facecolor": "#0D1117",
                     "axes.edgecolor": "#30363D", "text.color": "#E6EDF3",
                     "axes.labelcolor": "#8B949E", "xtick.color": "#8B949E",
                     "ytick.color": "#8B949E", "grid.color": "#21262D", "font.size": 12})

fig, ax = plt.subplots(figsize=(13, 6))
ax.plot(paid.equity.index, paid.equity.values * 10_000, color="#2DD4A7", lw=2, label="RSI 14 30/70")
ax.plot(paid.benchmark.index, paid.benchmark.values * 10_000, color="#E24B4A", lw=2, label="Buy & hold")
ax.set_yscale("log"); ax.grid(alpha=.4); ax.legend(frameon=False)
ax.set_title("$10,000 invested", color="#E6EDF3")
plt.show()
'''),

    md("""
## 4. The trade that decided it

This is the whole video. One position, entered on a textbook oversold signal in July 2007,
held through the entire crash because the exit condition never triggered.

The rule says: buy below 30, sell above 70, **hold in between**. Between July 2007 and
July 2009 the RSI never closed above 70. So it held.
"""),
    code('''
t = paid.trades.copy()
t["bars"] = (t["exit_date"] - t["entry_date"]).dt.days
worst = t.loc[t["net_return"].idxmin()]

print(f"Trades: {len(t)}")
print(f"Win rate: {(t['net_return'] > 0).mean():.1%}")
print()
print("WORST TRADE")
print(f"  entered {worst['entry_date'].date()}")
print(f"  exited  {worst['exit_date'].date()}")
print(f"  return  {worst['net_return']:.2%}")
print()
print(t.to_string(index=False))
'''),

    md("""
## 5. The drawdown

Both numbers below should be identical. A strategy that sits in cash roughly two thirds
of the time took the 2008 crash in full.

Depth is the number everyone quotes. Look at the recovery dates instead.
"""),
    code('''
def underwater(eq):
    dd = eq / eq.cummax() - 1
    bottom = dd.idxmin()
    peak = eq.loc[:bottom].idxmax()
    after = eq.loc[bottom:]
    rec = after[after >= eq.loc[peak]]
    return dd.min(), peak, bottom, (rec.index[0] if len(rec) else None)

for name, eq in [("Strategy", paid.equity), ("Buy & hold", paid.benchmark)]:
    d, pk, bt, rc = underwater(eq)
    print(f"{name:<11} {d:>8.2%}   peak {pk.date()}   bottom {bt.date()}   "
          f"recovered {rc.date() if rc is not None else 'never'}")
'''),

    md("""
## 6. Is it just the thresholds?

30 and 70 are conventions, not laws. Below is every combination of period, entry level
and exit level.

Some of them beat the benchmark. Before you get excited, look at the trade count of the
winners — picking the best of 150 tries mostly measures luck, and a "strategy" that
trades twice in twenty years isn't one.
"""),
    code('''
rows = []
for period in (5, 9, 14, 21, 25):
    for lo in (15, 20, 25, 30, 35):
        for hi in (65, 70, 75, 80, 85):
            pp = RsiParams(period, lo, hi)
            rr = run_single(df, p=pp, costs=COSTS, signal_fn=lambda c, _p=pp: rsi_signal(c, _p))
            rows.append({"period": period, "oversold": lo, "overbought": hi,
                         "cagr": rr.stats["cagr"], "max_dd": rr.stats["max_dd"],
                         "trades": rr.stats["n_trades"],
                         "delta_vs_bench": rr.stats["cagr"] - rr.stats["bench_cagr"]})

g = pd.DataFrame(rows).sort_values("cagr", ascending=False).reset_index(drop=True)
beat = (g["delta_vs_bench"] > 0).sum()
print(f"{len(g)} combinations, {beat} beat buy & hold ({beat/len(g):.0%})")
print(f"Median gap vs benchmark: {g['delta_vs_bench'].median()*100:+.2f} pp\\n")
print(g.head(10).to_string(index=False))
'''),

    md("""
## 7. Other markets

Same rule, same period, different instruments. If the edge were real it should show up
somewhere.
"""),
    code('''
for tic in ["QQQ", "GLD", "EFA"]:
    rw = yf.download(tic, start=START, end=END, auto_adjust=True, progress=False)
    if isinstance(rw.columns, pd.MultiIndex):
        rw.columns = rw.columns.get_level_values(0)
    d2 = rw.rename(columns=str.lower)[["open", "high", "low", "close"]].dropna()
    rr = run_single(d2, p=P, costs=COSTS, signal_fn=lambda c: rsi_signal(c, P))
    print(f"{tic}: {rr.stats['cagr']:>7.2%} vs buy & hold {rr.stats['bench_cagr']:>7.2%}"
          f"   ({rr.stats['n_trades']} trades)")
'''),

    md("""
## Your turn

Things worth changing:

- `TICKER` — does it work anywhere?
- `P = RsiParams(...)` — your own thresholds
- `COSTS` — set them to zero, it barely moves
- the exit rule in `rsi_signal` — add a time stop and watch what happens to that 2007 trade

If you get a different answer than I did, say so in the comments. If you find a mistake
in the methodology, definitely say so — that's a video of its own.

**No signals. No strategy courses. No performance promises.**

Nothing here is financial advice. This is an educational backtest of historical data.
Past performance tells you nothing about the future.
"""),
]


def main() -> int:
    nb = {
        "cells": CELLS,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
            "colab": {"provenance": [], "toc_visible": True},
        },
        "nbformat": 4,
        "nbformat_minor": 0,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)

    n_code = sum(c["cell_type"] == "code" for c in CELLS)
    print(f"Готово: {OUT}")
    print(f"Ячеек: {len(CELLS)} ({n_code} с кодом)")
    print("Движок и правило вердикта вшиты из исходников — расхождения с репозиторием нет.")
    print("\nПроверить перед публикацией: открыть в Colab и прогнать Run all.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
