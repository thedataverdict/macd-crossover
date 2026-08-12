"""
Data Verdict — Episode 1: MACD crossover
Запусти этот файл, чтобы получить все цифры для сценария.

    pip install yfinance pandas numpy matplotlib
    python run_episode1.py

Результат: печать в консоль + episode1_results.json + два графика PNG.
"""
import json
import warnings
import numpy as np
import pandas as pd

from dataverdict import (Costs, MacdParams, run_single, run_portfolio, report,
                         by_period, by_regime, param_grid, to_weekly)

warnings.filterwarnings("ignore")

START, END = "2005-01-01", "2025-12-31"
COSTS = Costs(commission_per_share=0.005, slippage_bps=5.0)
P = MacdParams(12, 26, 9)


def load(ticker: str) -> pd.DataFrame:
    import yfinance as yf
    raw = yf.download(ticker, start=START, end=END, auto_adjust=True,
                      progress=False, threads=False)
    if raw is None or raw.empty:
        raise RuntimeError(f"нет данных по {ticker}")
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    df = raw[["Open", "Close"]].rename(columns={"Open": "open", "Close": "close"})
    return df.dropna()


def sp500_tickers() -> list:
    """ТЕКУЩИЙ состав индекса. Это survivorship bias — см. предупреждение ниже."""
    tbl = pd.read_html("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies")[0]
    return [t.replace(".", "-") for t in tbl["Symbol"].tolist()]


def pct(x) -> str:
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.2%}"


def main(cross_section: bool = False, max_tickers: int = 100):
    out = {}

    print("\n" + "#" * 62)
    print("#  ЧАСТЬ 1 — SPY, чистый тест без survivorship bias")
    print("#" * 62)

    spy = load("SPY")
    print(f"\nБаров: {len(spy):,}   период: {spy.index[0].date()} — {spy.index[-1].date()}")

    free = run_single(spy, p=P, costs=Costs(0.0, 0.0), name="MACD — без издержек")
    paid = run_single(spy, p=P, costs=COSTS, name="MACD — с издержками")
    print("\n" + report(free))
    print("\n" + report(paid))

    out["nocost"] = free.stats
    out["main"] = paid.stats
    out["delta_pp"] = (paid.stats["bench_cagr"] - paid.stats["cagr"]) * 100
    out["cost_drag_pp"] = (free.stats["cagr"] - paid.stats["cagr"]) * 100

    print("\n--- СТРЕСС-ТЕСТ 1: по десятилетиям ---")
    per = by_period(spy, freq="10YE", p=P, costs=COSTS)
    print(per.to_string(index=False))
    out["by_decade"] = per.to_dict("records")

    print("\n--- СТРЕСС-ТЕСТ 2: тренд против боковика ---")
    reg = by_regime(spy, p=P, costs=COSTS)
    print(reg.to_string(index=False))
    out["by_regime"] = reg.to_dict("records")

    print("\n--- СТРЕСС-ТЕСТ 3: сетка параметров ---")
    grid = param_grid(spy, costs=COSTS)
    beat = int((grid["delta_vs_bench"] > 0).sum())
    print(f"Комбинаций протестировано: {len(grid)}")
    print(f"Обыграли buy & hold:       {beat}  ({beat/len(grid):.1%})")
    print("\nТоп-5:")
    print(grid.head().to_string(index=False))
    print("\nХудшие 3:")
    print(grid.tail(3).to_string(index=False))
    out["grid"] = {"n": len(grid), "n_beat_bench": beat,
                   "best": grid.iloc[0].to_dict(), "worst": grid.iloc[-1].to_dict()}

    print("\n--- ВАРИАНТ А: недельные бары ---")
    wk = run_single(to_weekly(spy), p=P, costs=COSTS, name="MACD weekly")
    print(report(wk))
    out["weekly"] = wk.stats

    print("\n--- ВАРИАНТ Б: фильтр по 200-дневной средней ---")
    flt = run_single(spy, p=P, costs=COSTS, trend_filter=True, name="MACD + 200DMA")
    print(report(flt))
    out["filtered"] = flt.stats

    _plots(paid, free, spy)

    if cross_section:
        print("\n" + "#" * 62)
        print("#  ЧАСТЬ 2 — корзина акций")
        print("#" * 62)
        print("""
!!! ПРЕДУПРЕЖДЕНИЕ О SURVIVORSHIP BIAS !!!
Список тикеров — ТЕКУЩИЙ состав S&P 500. Компании, вылетевшие
из индекса за 20 лет, в выборку не попали. Это завышает результат
И стратегии, И бенчмарка.
В ролике это надо назвать вслух. Либо честно сказать
"current constituents, survivorship bias present", либо
не заявлять, что bias устранён.
""")
        tickers = sp500_tickers()[:max_tickers]
        data = {}
        for i, t in enumerate(tickers, 1):
            try:
                data[t] = load(t)
            except Exception:
                continue
            if i % 20 == 0:
                print(f"  загружено {i}/{len(tickers)}")
        print(f"\nУспешно загружено: {len(data)} тикеров")
        rp = run_portfolio(data, p=P, costs=COSTS)
        print("\n" + report(rp))
        out["portfolio"] = rp.stats
        out["portfolio"]["survivorship_bias"] = True

    with open("episode1_results.json", "w") as f:
        json.dump(out, f, indent=2, default=str)

    _script_values(out)
    print("\nСохранено: episode1_results.json, equity.png, drawdown.png")


def _plots(paid, free, spy):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"figure.facecolor": "#0D1117", "axes.facecolor": "#0D1117",
                         "axes.edgecolor": "#30363D", "text.color": "#E6EDF3",
                         "axes.labelcolor": "#8B949E", "xtick.color": "#8B949E",
                         "ytick.color": "#8B949E", "grid.color": "#21262D",
                         "font.size": 13})

    fig, ax = plt.subplots(figsize=(16, 9))
    ax.plot(paid.benchmark.index, paid.benchmark.values, color="#8B949E", lw=2.5, label="Buy & hold")
    ax.plot(free.equity.index, free.equity.values, color="#5DCAA5", lw=1.8, ls="--", label="MACD — no costs")
    ax.plot(paid.equity.index, paid.equity.values, color="#2DD4A7", lw=3, label="MACD — with costs")
    ax.set_yscale("log"); ax.grid(alpha=.5); ax.legend(frameon=False, loc="upper left")
    ax.set_title("MACD crossover vs buy & hold — SPY, 2005–2025", pad=18, fontsize=18)
    fig.tight_layout(); fig.savefig("equity.png", dpi=140); plt.close(fig)

    fig, ax = plt.subplots(figsize=(16, 6))
    for s, c, lb in [(paid.benchmark, "#8B949E", "Buy & hold"), (paid.equity, "#E24B4A", "MACD")]:
        dd = s / s.cummax() - 1
        ax.fill_between(dd.index, dd.values, 0, color=c, alpha=.45, label=lb)
    ax.grid(alpha=.5); ax.legend(frameon=False, loc="lower left")
    ax.set_title("Drawdown", pad=14, fontsize=18)
    fig.tight_layout(); fig.savefig("drawdown.png", dpi=140); plt.close(fig)


def _script_values(out):
    m, f = out["main"], out["nocost"]
    print("\n" + "=" * 62)
    print("  ЗАГЛУШКИ ДЛЯ СЦЕНАРИЯ")
    print("=" * 62)
    rows = [
        ("【CAGR】", pct(m["cagr"])),
        ("【CAGR_NOCOST】", pct(f["cagr"])),
        ("【BENCH_CAGR】", pct(m["bench_cagr"])),
        ("【DELTA】", f"{out['delta_pp']:.1f} п.п."),
        ("【TRADES】", f"{m['n_trades']:,}"),
        ("【WINRATE】", pct(m["win_rate"])),
        ("【MAXDD】", pct(m["max_dd"])),
        ("【BENCH_DD】", pct(m["bench_max_dd"])),
        ("【PF】", f"{m['profit_factor']:.2f}"),
        ("【GRID_SIZE】", str(out["grid"]["n"])),
        ("【WEEKLY_RESULT】", pct(out["weekly"]["cagr"]) + f"  (сделок {out['weekly']['n_trades']})"),
        ("【FILTER_RESULT】", pct(out["filtered"]["cagr"]) + f"  (сделок {out['filtered']['n_trades']})"),
    ]
    for k, v in rows:
        print(f"  {k:<20} {v}")
    print("=" * 62)
    print(f"\n  ВЕРДИКТ: {_v(m)}")
    print(f"  Издержки съели {out['cost_drag_pp']:.2f} п.п. годовых\n")


def _v(s):
    if s["cagr"] <= s["bench_cagr"]:
        return "DOESN'T WORK"
    return "WORKS BUT NOT WORTH IT" if s["max_dd"] < s["bench_max_dd"] else "WORKS"


if __name__ == "__main__":
    import sys
    main(cross_section="--cross" in sys.argv)
