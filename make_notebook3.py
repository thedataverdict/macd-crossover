"""
Data Verdict — сборка Colab-ноутбука для выпуска 3 (Momentum 12-1).

    python make_notebook3.py

Как и в выпуске 2, движок вшивается ИЗ ИСХОДНИКОВ. Фраза «это ровно тот код, что в
видео» остаётся правдой только если её никто не переписывает руками.

Отличие от выпуска 2: там ноутбук доказывал, что стратегия проигрывает. Здесь он
должен дать зрителю самому переключить бенчмарк и увидеть, как один и тот же прогон
меняет вердикт. Поэтому ячейка 5 — не иллюстрация, а главный аргумент выпуска.

Результат: DataVerdict_Ep3_Momentum.ipynb
"""
from __future__ import annotations

import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "DataVerdict_Ep3_Momentum.ipynb")


def src(name: str) -> str:
    return open(os.path.join(HERE, name), encoding="utf-8").read()


def strip_import(code: str) -> str:
    """Убираем импорт verdict — в ноутбуке он вклеен выше, отдельного файла нет."""
    return re.sub(r"^import verdict as _verdict\n", "", code, flags=re.M).replace(
        "_verdict.", "")


def md(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip().splitlines(True)}


def code(text: str) -> dict:
    return {"cell_type": "code", "execution_count": None, "metadata": {},
            "outputs": [], "source": text.strip().splitlines(True)}


CELLS = [
    md("""
# Data Verdict — Episode 3: Cross-sectional Momentum 12-1

**Run all cells.** Nothing to install locally, no account needed.

This is the exact code behind the video. The interesting cell is number 5 — change the
benchmark and the verdict changes with it. That's the whole episode.

If you get a different answer than I did, tell me — especially if I got something wrong.

Video: https://www.youtube.com/@DataVerdict
Repo: https://github.com/thedataverdict/backtests
"""),
    code("!pip -q install yfinance"),

    md("""
## The verdict rule

Two axes: return, and return per unit of drawdown. Win on both — works. Lose on both —
doesn't work. Win on one and lose on the other — that's a trade, not a victory.

This is the rule I rewrote in this episode. `recheck_verdicts.py` in the repo runs both
the old and the new rule over every episode and shows that no published verdict moves.
"""),
    code(src("verdict.py")),

    md("""
## The engine

Two functions carry the strategy. `momentum_score` is the signal; the weights loop turns
scores into positions.

The line that matters is `applied = weights.shift(1)` — weights computed at the end of
month *t* are applied to the returns of month *t+1*. Delete the shift and the results
become beautiful and worthless.
"""),
    code(strip_import(src("momentum.py"))),

    md("## Load the data"),
    code('''
import warnings, numpy as np, pandas as pd, yfinance as yf
warnings.filterwarnings("ignore")

UNIVERSE = ["SPY", "QQQ", "IWM", "EFA", "EEM", "TLT", "IEF", "GLD", "DBC", "VNQ"]
START, END = "2005-01-01", "2025-12-31"

raw = yf.download(UNIVERSE, start=START, end=END, auto_adjust=True, progress=False)
px = raw["Close"] if isinstance(raw.columns, pd.MultiIndex) else raw[["Close"]]
px = px[[c for c in UNIVERSE if c in px.columns]].dropna()

print(f"{len(px):,} trading days, {px.index[0].date()} to {px.index[-1].date()}")
print(f"{px.shape[1]} funds: {', '.join(px.columns)}")
'''),

    md("""
## 1. The main test

Ranked once a month by the past twelve months of return, skipping the most recent one.
Top three, equal weight, held for the whole next month.

First without costs, then with. Costs come off turnover — the fraction of the portfolio
that actually changed hands.
"""),
    code('''
P = MomParams(lookback=12, skip=1, top_n=3)
COSTS = Costs(commission_bps=5.0, slippage_bps=5.0)

free = run(px, p=P, costs=Costs(0, 0), benchmark="SPY")
paid = run(px, p=P, costs=COSTS,       benchmark="SPY")

print(report(free, "Momentum - no costs"))
print()
print(report(paid, "Momentum - with costs"))
print(f"\\nCosts cost: {(free['stats']['cagr'] - paid['stats']['cagr'])*100:.2f} pp/yr")
'''),

    md("""
## 2. The two numbers the episode is about

Lower return than the index. Less than half the drawdown.

Under the old one-axis rule that's a failure. Under the two-axis rule it isn't — and the
gap between those two readings is why the rule got rewritten on camera.
"""),
    code('''
s = paid["stats"]
romad = s["cagr"] / abs(s["max_dd"])
bench_romad = s["bench_cagr"] / abs(s["bench_max_dd"])

print(f"                     momentum      SPY")
print(f"CAGR                  {s['cagr']:>7.2%}   {s['bench_cagr']:>7.2%}")
print(f"Max drawdown         {s['max_dd']:>8.2%}  {s['bench_max_dd']:>8.2%}")
print(f"Return per drawdown   {romad:>7.2f}   {bench_romad:>7.2f}")
print()
print(f"{s['cagr']/s['bench_cagr']:.1%} of the return, "
      f"{abs(s['max_dd']/s['bench_max_dd']):.1%} of the pain")
'''),

    md("## 3. Equity curves"),
    code('''
import matplotlib.pyplot as plt
plt.rcParams.update({"figure.facecolor": "#0D1117", "axes.facecolor": "#0D1117",
                     "axes.edgecolor": "#30363D", "text.color": "#E6EDF3",
                     "axes.labelcolor": "#8B949E", "xtick.color": "#8B949E",
                     "ytick.color": "#8B949E", "grid.color": "#21262D", "font.size": 12})

fig, ax = plt.subplots(figsize=(13, 6))
ax.plot(paid["equity"].index, paid["equity"].values * 10_000, color="#2DD4A7", lw=2,
        label="Momentum 12-1")
ax.plot(paid["benchmark"].index, paid["benchmark"].values * 10_000, color="#E24B4A", lw=2,
        label="SPY buy & hold")
ax.set_yscale("log"); ax.grid(alpha=.4); ax.legend(frameon=False)
ax.set_title("$10,000 invested", color="#E6EDF3")
plt.show()
'''),

    md("""
## 4. Where the drawdown went

Nobody put a crash filter in this code. There's no volatility switch and no moving
average. The defensiveness falls out of the ranking: by late 2008 the only things that
had gone up over the past year were bonds and gold, so that's what it held.

Watch the holdings column change.
"""),
    code('''
w = paid["weights"].loc["2007-06":"2009-06"]
defensive = {"TLT", "IEF", "GLD"}
share = []

for dt, row in w.iterrows():
    held = list(row[row > 0].index)
    if not held:
        continue
    d = len(defensive & set(held)) / len(held)
    share.append((str(dt.date()), d))
    print(f"  {dt.date()}   {', '.join(held):<20} {'defensive' if d > 0.5 else ''}")

late = [d for m, d in share if m >= "2008-06"]
print(f"\\nFrom June 2008 on, {np.mean(late):.0%} of holdings were treasuries or gold.")

for lo, hi, label in [("2008-01-01", "2009-06-30", "2008 crash"),
                      ("2020-02-01", "2020-06-30", "covid"),
                      ("2022-01-01", "2022-12-31", "2022")]:
    e = paid["equity"].loc[lo:hi]; b = paid["benchmark"].loc[lo:hi]
    print(f"{label:<12} momentum {float(e.iloc[-1]/e.iloc[0]-1):>7.1%}   "
          f"SPY {float(b.iloc[-1]/b.iloc[0]-1):>7.1%}")
'''),

    md("""
## 5. The benchmark question — the cell that matters

SPY is **inside** the basket. Comparing a rotation across ten funds to one of its own
ingredients answers a different question than the one most people think they're asking.

If SPY happens to be the best of the ten over twenty years, the rotation loses by
construction — no matter how good the ranking is.

Below: the same run, scored against SPY and against owning all ten equally. Same numbers,
two verdicts.
"""),
    code('''
vs_spy = run(px, p=P, costs=COSTS, benchmark="SPY")
vs_ew  = run(px, p=P, costs=COSTS, benchmark=None)   # None = equal-weight basket

for name, r in [("vs SPY", vs_spy), ("vs equal-weight basket", vs_ew)]:
    st = r["stats"]
    v = verdict(st)
    print(f"--- {name} ---")
    print(f"  strategy  {st['cagr']:>7.2%}   drawdown {st['max_dd']:>8.2%}")
    print(f"  benchmark {st['bench_cagr']:>7.2%}   drawdown {st['bench_max_dd']:>8.2%}")
    print(f"  VERDICT: {v.label}")
    print(f"  {v.reason}\\n")
'''),

    md("""
## 6. Stress test: time

Split the twenty years into four blocks. One result proves nothing.

Look at which block it won, and then ask yourself whether you'd have held it through the
other three.
"""),
    code('''
for lo, hi in [("2005", "2009"), ("2010", "2014"), ("2015", "2019"), ("2020", "2025")]:
    sub = px.loc[lo:hi]
    if len(sub) < 500:
        continue
    r = run(sub, p=P, costs=COSTS, benchmark="SPY")
    st = r["stats"]
    print(f"{lo}-{hi}:  momentum {st['cagr']:>7.2%}   SPY {st['bench_cagr']:>7.2%}"
          f"   ({(st['cagr']-st['bench_cagr'])*100:+.2f} pp)")
'''),

    md("""
## 7. Stress test: parameters

Every combination of lookback, skip month and how many funds to hold.

Before you get excited about the best one, look at its turnover — and remember it's the
best of thirty-two tries, which mostly measures luck.
"""),
    code('''
rows = []
for lb in (3, 6, 9, 12):
    for sk in (0, 1):
        for tn in (1, 2, 3, 5):
            r = run(px, p=MomParams(lb, sk, tn), costs=COSTS, benchmark="SPY")
            st = r["stats"]
            rows.append({"lookback": lb, "skip": sk, "top_n": tn,
                         "cagr": st["cagr"], "delta": st["cagr"] - st["bench_cagr"],
                         "max_dd": st["max_dd"], "turnover": st["avg_turnover"]})

g = pd.DataFrame(rows).sort_values("cagr", ascending=False).reset_index(drop=True)
beat = int((g["delta"] > 0).sum())
print(f"{len(g)} combinations, {beat} beat SPY")
print(f"Median gap: {g['delta'].median()*100:+.2f} pp per year\\n")
print(g.to_string(index=False))
'''),

    md("""
## 8. The obvious fix that doesn't work

Absolute momentum: if the winner's own return is negative, go to cash instead.

It sounds like it should help in a crash. It doesn't — and the drawdown doesn't improve
at all, because the drawdown never came from being in the market at the wrong time.
"""),
    code('''
ab = run(px, p=MomParams(12, 1, 3, absolute=True), costs=COSTS, benchmark="SPY")
print(report(ab, "Momentum + absolute filter"))
'''),

    md("""
## Your turn

Things worth changing:

- `benchmark=` in cell 5 — this is the one. Pick a different comparison and watch the
  verdict move without a single number in the strategy changing.
- `UNIVERSE` — take SPY out of the basket entirely and see what happens
- `P = MomParams(...)` — your own lookback and holding count
- `COSTS` — set them to zero, the gap barely moves

The honest weak spot: this is one basket over one twenty-year window, and the block it
won is the block with the crash in it. If you can construct a case where the new verdict
rule is softer than the old one in a way I've missed, that's a video.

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
    print("Особенно ячейку 5 — на ней держится весь выпуск.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
