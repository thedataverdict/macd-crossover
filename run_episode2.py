"""
Data Verdict — Episode 2: RSI 70/30

    pip install yfinance pandas numpy matplotlib
    python run_episode2.py

Печатает все цифры для сценария + episode2_results.json.
"""
import json
import warnings
import numpy as np
import pandas as pd

from dataverdict import (Costs, RsiParams, rsi, rsi_signal, run_single, report,
                         by_period, by_regime, to_weekly)

warnings.filterwarnings("ignore")

START, END, TICKER = "2005-01-01", "2025-12-31", "SPY"
COSTS = Costs(commission_per_share=0.005, slippage_bps=5.0)
P = RsiParams(14, 30, 70)


def load(t=TICKER):
    import yfinance as yf
    raw = yf.download(t, start=START, end=END, auto_adjust=True, progress=False)
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    return raw[["Open", "Close"]].rename(columns={"Open": "open", "Close": "close"}).dropna()


def run(df, p=P, costs=COSTS, name=None, **kw):
    return run_single(df, p=p, costs=costs, name=name or f"RSI {p.label()}",
                      signal_fn=lambda c: rsi_signal(c, p), **kw)


def grid(df, costs=COSTS):
    rows = []
    for per in (5, 7, 9, 14, 21, 25):
        for os_ in (15, 20, 25, 30, 35):
            for ob in (65, 70, 75, 80, 85):
                pp = RsiParams(per, os_, ob)
                try:
                    r = run(df, p=pp, costs=costs)
                except ValueError:
                    continue
                rows.append({"period": per, "oversold": os_, "overbought": ob,
                             "cagr": r.stats["cagr"],
                             "delta_vs_bench": r.stats["cagr"] - r.stats["bench_cagr"],
                             "max_dd": r.stats["max_dd"], "n_trades": r.stats["n_trades"]})
    g = pd.DataFrame(rows)
    # комбинации без единой сделки — вырожденный случай, в сетке им не место
    g = g[g["n_trades"] > 0]
    return g.sort_values("cagr", ascending=False).reset_index(drop=True)


def pct(x):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.2%}"


def main():
    out = {}
    print("\n" + "#" * 62)
    print("#  DATA VERDICT — ВЫПУСК 2: RSI 70/30 на SPY")
    print("#" * 62)

    df = load()
    print(f"\nБаров: {len(df):,}   период: {df.index[0].date()} — {df.index[-1].date()}")

    r = rsi(df["close"], P.period)
    below = (r < P.oversold).mean()
    above = (r > P.overbought).mean()
    print(f"\nRSI ниже {P.oversold}: {below:.2%} времени   выше {P.overbought}: {above:.2%} времени")
    out["pct_below"], out["pct_above"] = float(below), float(above)

    free = run(df, costs=Costs(0, 0), name="RSI — без издержек")
    paid = run(df, name="RSI — с издержками")
    print("\n" + report(free)); print("\n" + report(paid))
    out["nocost"], out["main"] = free.stats, paid.stats
    out["delta_pp"] = (paid.stats["bench_cagr"] - paid.stats["cagr"]) * 100
    out["cost_drag_pp"] = (free.stats["cagr"] - paid.stats["cagr"]) * 100

    print("\n--- СТРЕСС-ТЕСТ 1: по десятилетиям ---")
    per = by_period(df, freq="10YE", p=P, costs=COSTS,
                    signal_fn=lambda c: rsi_signal(c, P))
    print(per.to_string(index=False)); out["by_decade"] = per.to_dict("records")

    print("\n--- СТРЕСС-ТЕСТ 2: тренд против боковика ---")
    reg = by_regime(df, p=P, costs=COSTS, signal_fn=lambda c: rsi_signal(c, P))
    print(reg.to_string(index=False)); out["by_regime"] = reg.to_dict("records")

    print("\n--- СТРЕСС-ТЕСТ 3: сетка порогов ---")
    g = grid(df); g.to_csv("episode2_grid.csv", index=False)
    beat = int((g["delta_vs_bench"] > 0).sum())
    print(f"Комбинаций: {len(g)}   обыграли buy & hold: {beat} ({beat/len(g):.1%})")
    print("\nТоп-5:");  print(g.head().to_string(index=False))
    print("\nХудшие 3:"); print(g.tail(3).to_string(index=False))
    out["grid"] = {"n": len(g), "n_beat_bench": beat,
                   "best": g.iloc[0].to_dict(), "worst": g.iloc[-1].to_dict()}

    print("\n--- ВАРИАНТ А: недельные бары ---")
    wk = run(to_weekly(df), name="RSI weekly"); print(report(wk)); out["weekly"] = wk.stats

    print("\n--- ВАРИАНТ Б: другие рынки ---")
    cross = {}
    for t in ("QQQ", "GLD", "EFA"):
        try:
            d2 = load(t); rr = run(d2, name=f"RSI on {t}")
            cross[t] = {"cagr": rr.stats["cagr"], "bench": rr.stats["bench_cagr"],
                        "n_trades": rr.stats["n_trades"]}
            print(f"  {t}:  {pct(rr.stats['cagr'])}  против buy & hold {pct(rr.stats['bench_cagr'])}"
                  f"   сделок {rr.stats['n_trades']}")
        except Exception as e:
            print(f"  {t}: не загрузилось ({e})")
    out["cross_asset"] = cross

    with open("episode2_results.json", "w") as f:
        json.dump(out, f, indent=2, default=str)

    m, fr = out["main"], out["nocost"]
    print("\n" + "=" * 62)
    print("  ЦИФРЫ ДЛЯ СЦЕНАРИЯ")
    print("=" * 62)
    for k, v in [
        ("CAGR с издержками", pct(m["cagr"])),
        ("CAGR без издержек", pct(fr["cagr"])),
        ("Buy & hold", pct(m["bench_cagr"])),
        ("Отставание", f"{out['delta_pp']:.2f} п.п."),
        ("Сделок", f"{m['n_trades']:,}"),
        ("Win rate", pct(m["win_rate"])),
        ("Profit factor", f"{m['profit_factor']:.2f}"),
        ("Просадка", f"{pct(m['max_dd'])} против {pct(m['bench_max_dd'])}"),
        ("Время в рынке", pct(m["exposure"])),
        ("RSI < 30", pct(below)),
        ("RSI > 70", pct(above)),
        ("Комбинаций в сетке", str(out["grid"]["n"])),
        ("Обыграли бенчмарк", str(out["grid"]["n_beat_bench"])),
        ("Недельные бары", pct(out["weekly"]["cagr"]) + f" ({out['weekly']['n_trades']} сделок)"),
    ]:
        print(f"  {k:<22} {v}")
    v = "DOESN'T WORK" if m["cagr"] <= m["bench_cagr"] else (
        "WORKS BUT NOT WORTH IT" if m["max_dd"] < m["bench_max_dd"] else "WORKS")
    print("=" * 62)
    print(f"  ВЕРДИКТ: {v}\n")
    print("Сохранено: episode2_results.json, episode2_grid.csv")


if __name__ == "__main__":
    main()
