"""
Data Verdict — графика выпуска 2 (RSI). 1920x1080 в ../выпуск-02-rsi/4-графики/

    python make_graphics2.py
"""
import json, pathlib
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

from dataverdict import Costs, RsiParams, rsi, rsi_signal, run_single, to_weekly
from run_episode2 import load, grid, P, COSTS

OUT = pathlib.Path("../выпуск-02-rsi/4-графики"); OUT.mkdir(parents=True, exist_ok=True)

# Lato — тот же шрифт, что в make_thumbnails.py. Один на превью и на графику
# внутри ролика: в связке «обложка -> первый кадр» разнобой заметен.
# Если Lato не установлен, тихо откатываемся на DejaVu, чтобы скрипт не падал.
from matplotlib import font_manager as _fm
FAMILY = "Lato" if "Lato" in {f.name for f in _fm.fontManager.ttflist} else "DejaVu Sans"
BG, FG, MUTED, TEAL, RED, GREY, GRID = "#0D1117", "#E6EDF3", "#8B949E", "#2DD4A7", "#E24B4A", "#8B949E", "#21262D"
plt.rcParams.update({"figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG,
    "axes.edgecolor": GRID, "text.color": FG, "axes.labelcolor": MUTED, "xtick.color": MUTED,
    "ytick.color": MUTED, "grid.color": GRID, "font.size": 22, "font.family": FAMILY,
    "axes.spines.top": False, "axes.spines.right": False})
FIG = (19.2, 10.8)

def save(fig, n): fig.savefig(OUT / n, dpi=100); plt.close(fig); print("  ", n)

def card(lines, name, gap=0.055):
    """
    Карточка из строк по центру.

    Раньше позиции считались от суммы кеглей — на перепаде 260 -> 50 расчёт
    разъезжался, и в 01-hook.png красная подпись налезала на цифры. Теперь
    каждая следующая строка ставится под ФАКТИЧЕСКИМ нижним краем предыдущей
    (get_window_extent), поэтому наложение невозможно независимо от кеглей.

    gap — отступ между строками в долях высоты кадра.
    """
    fig = plt.figure(figsize=FIG)
    lines = [l for l in lines if l[0]]          # пустые распорки больше не нужны
    total = sum(s for _, s, _ in lines) * 1.7 / 1000
    y = 0.5 + total / 2
    renderer = None

    for i, (txt, sz, col) in enumerate(lines):
        weight = "black" if i == 0 else "normal"
        t = fig.text(0.5, y, txt, ha="center", va="top",
                     fontsize=sz, color=col, weight=weight)
        if renderer is None:
            fig.canvas.draw()
            renderer = fig.canvas.get_renderer()
        bb = t.get_window_extent(renderer)
        y = bb.y0 / fig.bbox.height - gap      # следующая строка — под этой

    save(fig, name)

def run(df, p=P, **kw):
    return run_single(df, p=p, costs=COSTS, signal_fn=lambda c: rsi_signal(c, p), **kw)

def main():
    print("Загружаю SPY...")
    df = load()
    r = run(df); s = r.stats
    ind = rsi(df["close"], P.period)
    print("Рисую:")

    card([("89%", 300, FG), ("win rate   ·   and it still loses", 52, RED)], "01-hook.png")

    fig = plt.figure(figsize=FIG)
    fig.text(0.08, 0.88, "TEST RULES", fontsize=44, color=TEAL)
    for i, (k, v) in enumerate([("Instrument", "SPY — S&P 500 index fund"),
            ("Period", "2005 – 2025, daily bars"), ("Entry", "RSI(14) closes below 30"),
            ("Exit", "RSI(14) closes above 70"), ("In between", "hold the position"),
            ("Execution", "signal on close, fill next open"),
            ("Costs", "$0.005 / share + 5 bps slippage"), ("Benchmark", "buy SPY and do nothing")]):
        y = 0.76 - i * 0.082
        fig.text(0.08, y, k, fontsize=28, color=MUTED); fig.text(0.36, y, v, fontsize=32, color=FG)
    fig.text(0.08, 0.06, "Not financial advice. Educational backtest only.", fontsize=22, color=MUTED)
    save(fig, "02-rules.png")

    # RSI бывает ниже 30 крайне редко
    below = int((ind < P.oversold).sum()); tot = len(ind)
    # Проценты считаем, а не пишем руками: в первом выпуске захардкоженное
    # число один раз уже разошлось с прогоном.
    card([(f"{below}", 260, FG),
          (f"days out of {tot:,}   ·   RSI closed below 30", 46, MUTED),
          (f"{below / tot:.2%} of the time", 64, RED)], "03-how-rare.png")

    # метрики, которые выглядят прекрасно
    fig = plt.figure(figsize=FIG)
    fig.text(0.5, 0.90, "THE NUMBERS THAT LOOK GOOD", ha="center", fontsize=44, color=TEAL)
    for i, (k, v) in enumerate([("Win rate", f"{s['win_rate']:.1%}"),
            ("Profit factor", f"{s['profit_factor']:.2f}"), ("Trades in 20 years", f"{s['n_trades']}"),
            ("Cost drag", "0.10 pp")]):
        y = 0.70 - i * 0.15
        fig.text(0.22, y, k, fontsize=36, color=MUTED); fig.text(0.74, y, v, ha="right", fontsize=56, color=FG)
    save(fig, "04-good-metrics.png")

    # equity + доллары
    fig, ax = plt.subplots(figsize=FIG)
    ax.plot(r.benchmark, color=GREY, lw=4, label="Buy & hold")
    ax.plot(r.equity, color=TEAL, lw=5, label="RSI 14 / 30–70")
    ax.set_yscale("log"); ax.grid(alpha=.6); ax.legend(frameon=False, fontsize=30, loc="upper left")
    ax.set_title("$1 invested, 2005–2025", fontsize=40, color=FG, pad=30, loc="left")
    fig.tight_layout(); save(fig, "05-equity.png")

    st = 10000 * (1 + s["total_return"]); bn = 10000 * (1 + s["bench_total_return"])
    fig = plt.figure(figsize=FIG)
    fig.text(0.5, 0.86, "$10,000 invested in 2005", ha="center", fontsize=40, color=MUTED)
    for x, lbl, val, col in [(0.25, "RSI 30/70", st, RED), (0.75, "Buy & hold", bn, TEAL)]:
        fig.text(x, 0.58, f"${val:,.0f}", ha="center", fontsize=104, color=col)
        fig.text(x, 0.42, lbl, ha="center", fontsize=36, color=MUTED)
    fig.text(0.5, 0.20, f"{bn/st:.1f}x difference", ha="center", fontsize=48, color=FG)
    save(fig, "06-dollars.png")

    # ГЛАВНЫЙ КАДР: сделка 2007–2009
    win = df.loc["2007-01-01":"2010-06-30"]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=FIG, sharex=True,
                                 gridspec_kw={"height_ratios": [2.2, 1]})
    a1.plot(win.index, win["close"], color=FG, lw=3)
    a1.axvspan(pd.Timestamp("2007-07-30"), pd.Timestamp("2009-07-24"), color=RED, alpha=.13)
    a1.axvline(pd.Timestamp("2007-07-30"), color=TEAL, lw=3)
    a1.axvline(pd.Timestamp("2009-07-24"), color=RED, lw=3)
    a1.text(pd.Timestamp("2007-08-05"), win["close"].max() * .97, "BUY  2007-07-30",
            fontsize=26, color=TEAL)
    a1.text(pd.Timestamp("2009-07-28"), win["close"].max() * .97, "SELL  2009-07-24",
            fontsize=26, color=RED)
    a1.set_ylabel("SPY", fontsize=26); a1.grid(alpha=.5)
    a1.set_title("One trade. 501 trading days. −30.3%", fontsize=42, color=FG, pad=28, loc="left")
    a1.set_ylim(win["close"].min() * 0.93, win["close"].max() * 1.10)
    iw = ind.loc[win.index]
    a2.plot(iw.index, iw.values, color=TEAL, lw=2.5)
    a2.axhline(70, color=RED, lw=2, ls="--"); a2.axhline(30, color=GREY, lw=2, ls="--")
    a2.text(iw.index[5], 78, "exit needs RSI above 70 — it took two years", fontsize=24, color=RED)
    a2.set_ylabel("RSI", fontsize=26); a2.set_ylim(0, 100); a2.grid(alpha=.5)
    fig.tight_layout(); save(fig, "07-the-trade.png")

    # просадки одна под другой
    fig, ax = plt.subplots(figsize=FIG)
    for ser, col, lb in [(r.benchmark, GREY, "Buy & hold"), (r.equity, RED, "RSI strategy")]:
        dd = (ser / ser.cummax() - 1) * 100
        ax.fill_between(dd.index, dd.values, 0, color=col, alpha=.5, label=lb)
    ax.grid(alpha=.5); ax.legend(frameon=False, fontsize=30, loc="lower left")
    ax.set_ylabel("drawdown, %", fontsize=28)
    ax.set_title(f"Identical crash: {s['max_dd']:.2%} vs {s['bench_max_dd']:.2%}",
                 fontsize=40, color=FG, pad=30, loc="left")
    fig.tight_layout(); save(fig, "08-drawdown.png")

    # сетка порогов
    g = grid(df); g.to_csv(OUT / "grid.csv", index=False)
    b = s["bench_cagr"]; beat = int((g["delta_vs_bench"] > 0).sum())
    fig, ax = plt.subplots(figsize=FIG)
    ax.scatter(range(len(g)), g["cagr"] * 100, s=110, color=TEAL, alpha=.85, edgecolors="none", zorder=3)
    ax.axhline(b * 100, color=RED, lw=4, zorder=2)
    ax.text(len(g) * .985, b * 100 + .35, f"BUY & HOLD  {b:.2%}", ha="right", fontsize=32, color=RED)
    ax.set_xlabel("threshold combination", fontsize=28); ax.set_ylabel("CAGR, %", fontsize=30)
    ax.grid(alpha=.4)
    ax.set_title(f"{len(g)} combinations.  {beat} beat buy & hold.  Best one made 2 trades.",
                 fontsize=38, color=FG, pad=30, loc="left")
    fig.tight_layout(); save(fig, "09-grid.png")

    # кросс-ассет
    res = json.load(open("episode2_results.json")).get("cross_asset", {})
    if res:
        fig, ax = plt.subplots(figsize=FIG)
        ks = list(res); x = np.arange(len(ks)); w = .36
        ax.bar(x - w/2, [res[k]["cagr"]*100 for k in ks], w, color=RED, label="RSI")
        ax.bar(x + w/2, [res[k]["bench"]*100 for k in ks], w, color=GREY, label="Buy & hold")
        ax.set_xticks(x, ks, fontsize=34); ax.set_ylabel("CAGR, %", fontsize=28)
        ax.grid(axis="y", alpha=.5); ax.legend(frameon=False, fontsize=30)
        ax.set_title("Same rule, other markets. Loses everywhere.", fontsize=40, color=FG, pad=30, loc="left")
        fig.tight_layout(); save(fig, "10-cross-asset.png")

    # вердикт
    fig = plt.figure(figsize=FIG)
    ax = fig.add_axes([0.14, 0.36, 0.72, 0.28]); ax.set_facecolor(BG)
    for sp in ax.spines.values(): sp.set_visible(True); sp.set_color(RED); sp.set_linewidth(6)
    ax.set_xticks([]); ax.set_yticks([])
    ax.text(.5, .5, "DOESN'T WORK", ha="center", va="center", fontsize=118, color=RED, transform=ax.transAxes)
    fig.text(.5, .25, "Win rate tells you how often you were right. Nothing else.",
             ha="center", fontsize=36, color=MUTED)
    save(fig, "11-verdict.png")
    print(f"\nГотово -> {OUT.resolve()}")

if __name__ == "__main__":
    main()
