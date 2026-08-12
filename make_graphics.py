"""
Data Verdict — генерация всей графики для монтажа выпуска 1.

    python make_graphics.py

Кладёт готовые PNG 1920x1080 в ../выпуск-01-macd/4-графики/
Данные тянет заново, занимает около минуты.
"""
import pathlib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

from dataverdict import Costs, MacdParams, run_single, param_grid, by_period, by_regime, to_weekly

OUT = pathlib.Path("../выпуск-01-macd/4-графики")
OUT.mkdir(parents=True, exist_ok=True)

BG, PANEL, GRID = "#0D1117", "#161B22", "#21262D"
FG, MUTED, TEAL, RED, GREY = "#E6EDF3", "#8B949E", "#2DD4A7", "#E24B4A", "#8B949E"
START, END, TICKER = "2005-01-01", "2025-12-31", "SPY"
COSTS, P = Costs(0.005, 5.0), MacdParams(12, 26, 9)

plt.rcParams.update({
    "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG,
    "axes.edgecolor": GRID, "text.color": FG, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "grid.color": GRID,
    "font.size": 22, "font.family": "DejaVu Sans",
    "axes.spines.top": False, "axes.spines.right": False,
})
FIG = (19.2, 10.8)


def save(fig, name):
    fig.savefig(OUT / name, dpi=100)
    plt.close(fig)
    print("  ", name)


def card(lines, name):
    """Полноэкранная карточка: список (текст, размер, цвет)."""
    fig = plt.figure(figsize=FIG)
    total = sum(sz for _, sz, _ in lines) * 1.7
    y = 0.5 + total / 2000
    for txt, sz, col in lines:
        y -= sz * 1.7 / 1000
        fig.text(0.5, y, txt, ha="center", va="center", fontsize=sz, color=col)
    save(fig, name)


def load():
    import yfinance as yf
    raw = yf.download(TICKER, start=START, end=END, auto_adjust=True, progress=False)
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    return raw[["Open", "Close"]].rename(columns={"Open": "open", "Close": "close"}).dropna()


def main():
    print("Загружаю данные...")
    df = load()
    free = run_single(df, p=P, costs=Costs(0, 0))
    paid = run_single(df, p=P, costs=COSTS)
    s, b = paid.stats, paid.stats["bench_cagr"]
    print("Рисую:")

    # --- 01 хук ---
    card([("MACD", 200, FG), ("", 20, BG),
          ("123 versions   ·   20 years", 52, TEAL)], "01-hook.png")

    # --- 02 правила теста ---
    fig = plt.figure(figsize=FIG)
    fig.text(0.08, 0.88, "TEST RULES", fontsize=44, color=TEAL)
    rows = [("Instrument", "SPY — S&P 500 index fund"),
            ("Period", "2005 – 2025, daily bars"),
            ("Signal", "MACD 12 / 26 / 9 crossover"),
            ("Execution", "signal on close, fill next open"),
            ("Commission", "$0.005 per share"),
            ("Slippage", "5 basis points"),
            ("Benchmark", "buy SPY and do nothing")]
    for i, (k, v) in enumerate(rows):
        y = 0.74 - i * 0.088
        fig.text(0.08, y, k, fontsize=30, color=MUTED)
        fig.text(0.34, y, v, fontsize=34, color=FG)
    fig.text(0.08, 0.06, "Not financial advice. Educational backtest only.",
             fontsize=22, color=MUTED)
    save(fig, "02-rules.png")

    # --- 05 equity ---
    fig, ax = plt.subplots(figsize=FIG)
    ax.plot(paid.benchmark, color=GREY, lw=4, label="Buy & hold")
    ax.plot(free.equity, color="#5DCAA5", lw=2.5, ls="--", label="MACD — no costs")
    ax.plot(paid.equity, color=TEAL, lw=5, label="MACD — with costs")
    ax.set_yscale("log"); ax.grid(alpha=.6)
    ax.legend(frameon=False, fontsize=28, loc="upper left")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}x"))
    ax.set_title("$1 invested, 2005–2025", fontsize=40, color=FG, pad=30, loc="left")
    fig.tight_layout(); save(fig, "05-equity.png")

    # --- 05 доллары ---
    strat = 10000 * (1 + s["total_return"])
    bench = 10000 * (1 + s["bench_total_return"])
    fig = plt.figure(figsize=FIG)
    fig.text(0.5, 0.86, "$10,000 invested in 2005", ha="center", fontsize=40, color=MUTED)
    for x, lbl, val, col in [(0.25, "MACD strategy", strat, RED), (0.75, "Buy & hold", bench, TEAL)]:
        fig.text(x, 0.60, f"${val:,.0f}", ha="center", fontsize=104, color=col)
        fig.text(x, 0.44, lbl, ha="center", fontsize=36, color=MUTED)
    fig.text(0.5, 0.20, f"{bench/strat:.1f}x difference", ha="center", fontsize=48, color=FG)
    save(fig, "05-dollars.png")

    # --- 05 метрики ---
    fig = plt.figure(figsize=FIG)
    fig.text(0.5, 0.90, "THE NUMBERS", ha="center", fontsize=44, color=TEAL)
    met = [("CAGR", f"{s['cagr']:.2%}", f"{s['bench_cagr']:.2%}"),
           ("Max drawdown", f"{s['max_dd']:.1%}", f"{s['bench_max_dd']:.1%}"),
           ("Time in market", f"{s['exposure']:.0%}", "100%"),
           ("Trades", f"{s['n_trades']:,}", "1"),
           ("Win rate", f"{s['win_rate']:.1%}", "—"),
           ("Profit factor", f"{s['profit_factor']:.2f}", "—")]
    fig.text(0.46, 0.78, "STRATEGY", ha="center", fontsize=26, color=MUTED)
    fig.text(0.76, 0.78, "BUY & HOLD", ha="center", fontsize=26, color=MUTED)
    for i, (k, a, c) in enumerate(met):
        y = 0.68 - i * 0.105
        fig.text(0.12, y, k, fontsize=32, color=MUTED)
        fig.text(0.46, y, a, ha="center", fontsize=40, color=FG)
        fig.text(0.76, y, c, ha="center", fontsize=40, color=GREY)
    save(fig, "05-metrics.png")

    # --- 06 десятилетия ---
    per = by_period(df, freq="10YE", p=P, costs=COSTS)
    fig, ax = plt.subplots(figsize=FIG)
    x = np.arange(len(per)); w = 0.36
    ax.bar(x - w/2, per["cagr"] * 100, w, color=RED, label="MACD")
    ax.bar(x + w/2, per["bench_cagr"] * 100, w, color=GREY, label="Buy & hold")
    ax.set_xticks(x, ["2006–2015", "2016–2025"][:len(per)], fontsize=34)
    ax.set_ylabel("CAGR, %", fontsize=30); ax.grid(axis="y", alpha=.5)
    ax.legend(frameon=False, fontsize=30)
    ax.set_title("It lost in both decades", fontsize=40, color=FG, pad=30, loc="left")
    for xi, (a, c) in enumerate(zip(per["cagr"], per["bench_cagr"])):
        ax.text(xi - w/2, a*100 + .3, f"{a:.1%}", ha="center", fontsize=28, color=FG)
        ax.text(xi + w/2, c*100 + .3, f"{c:.1%}", ha="center", fontsize=28, color=FG)
    fig.tight_layout(); save(fig, "06-decades.png")

    # --- 06 режимы ---
    reg = by_regime(df, p=P, costs=COSTS)
    fig, ax = plt.subplots(figsize=FIG)
    x = np.arange(len(reg))
    ax.bar(x, reg["cagr"] * 100, 0.45, color=[TEAL if v > 0 else RED for v in reg["cagr"]])
    ax.set_xticks(x, [r.upper() for r in reg["regime"]], fontsize=36)
    ax.set_ylabel("CAGR, %", fontsize=30); ax.grid(axis="y", alpha=.5)
    for xi, v in enumerate(reg["cagr"]):
        ax.text(xi, v*100 + .1, f"{v:.2%}", ha="center", fontsize=34, color=FG)
    ax.set_title("Backwards: it does better in chop than in trends",
                 fontsize=38, color=FG, pad=30, loc="left")
    fig.tight_layout(); save(fig, "06-regime.png")

    # --- 06 сетка параметров — главный кадр ---
    grid = param_grid(df, costs=COSTS)
    grid.to_csv(OUT / "grid.csv", index=False)
    fig, ax = plt.subplots(figsize=FIG)
    ax.scatter(range(len(grid)), grid["cagr"] * 100, s=110, color=TEAL,
               alpha=.85, edgecolors="none", zorder=3)
    ax.axhline(b * 100, color=RED, lw=4, zorder=2)
    ax.text(len(grid) * 0.985, b * 100 + .35, f"BUY & HOLD  {b:.2%}",
            ha="right", fontsize=32, color=RED)
    ax.set_xlabel("parameter combination", fontsize=28)
    ax.set_ylabel("CAGR, %", fontsize=30); ax.grid(alpha=.4)
    ax.set_ylim(-0.5, b * 100 + 2)
    beat = int((grid["delta_vs_bench"] > 0).sum())
    ax.set_title(f"{len(grid)} combinations tested.  {beat} beat buy & hold.",
                 fontsize=42, color=FG, pad=30, loc="left")
    fig.tight_layout(); save(fig, "06-grid.png")

    # --- 07 вердикт ---
    fig = plt.figure(figsize=FIG)
    fig.patch.set_facecolor(BG)
    ax = fig.add_axes([0.14, 0.36, 0.72, 0.28]); ax.set_facecolor(BG)
    for sp in ax.spines.values():
        sp.set_visible(True); sp.set_color(RED); sp.set_linewidth(6)
    ax.set_xticks([]); ax.set_yticks([])
    ax.text(0.5, 0.5, "DOESN'T WORK", ha="center", va="center",
            fontsize=118, color=RED, transform=ax.transAxes)
    fig.text(0.5, 0.25, "The signal is real. The problem is sitting in cash.",
             ha="center", fontsize=38, color=MUTED)
    save(fig, "07-verdict.png")

    # --- 08 недельные и фильтр ---
    wk = run_single(to_weekly(df), p=P, costs=COSTS)
    flt = run_single(df, p=P, costs=COSTS, trend_filter=True)
    fig = plt.figure(figsize=FIG)
    fig.text(0.5, 0.90, "FEWER TRADES, SAME ANSWER", ha="center", fontsize=44, color=TEAL)
    cols = [("Daily", s["n_trades"], s["cagr"]),
            ("Weekly", wk.stats["n_trades"], wk.stats["cagr"]),
            ("200-DMA filter", flt.stats["n_trades"], flt.stats["cagr"])]
    for i, (lbl, n, c) in enumerate(cols):
        x = 0.2 + i * 0.3
        fig.text(x, 0.70, lbl, ha="center", fontsize=36, color=MUTED)
        fig.text(x, 0.55, f"{n:,}", ha="center", fontsize=76, color=FG)
        fig.text(x, 0.46, "trades", ha="center", fontsize=26, color=MUTED)
        fig.text(x, 0.30, f"{c:.2%}", ha="center", fontsize=64, color=TEAL)
        fig.text(x, 0.22, "CAGR", ha="center", fontsize=26, color=MUTED)
    save(fig, "08-frequency.png")

    # --- 08 просадки ---
    fig, ax = plt.subplots(figsize=FIG)
    for ser, col, lbl in [(paid.benchmark, GREY, "Buy & hold"), (paid.equity, RED, "MACD")]:
        dd = (ser / ser.cummax() - 1) * 100
        ax.fill_between(dd.index, dd.values, 0, color=col, alpha=.5, label=lbl)
    ax.grid(alpha=.5); ax.legend(frameon=False, fontsize=30, loc="lower left")
    ax.set_ylabel("drawdown, %", fontsize=30)
    ax.set_title(f"Half the drawdown: {s['max_dd']:.0%} vs {s['bench_max_dd']:.0%}",
                 fontsize=40, color=FG, pad=30, loc="left")
    fig.tight_layout(); save(fig, "08-drawdown.png")

    print(f"\nГотово. Файлы в {OUT.resolve()}")


if __name__ == "__main__":
    main()
