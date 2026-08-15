"""Проверка ключевого факта выпуска 2: когда случилась просадка и что делала стратегия в 2008.

    python verify_ep2.py

Печатает на экран и сохраняет episode2_verify.json
"""
import json
import pandas as pd
from dataverdict import Costs, RsiParams, rsi, rsi_signal, run_single
from run_episode2 import load, P, COSTS

out = {}
df = load()
r = run_single(df, p=P, costs=COSTS, name="RSI", signal_fn=lambda c: rsi_signal(c, P))


def dd_info(eq, label):
    dd = eq / eq.cummax() - 1
    bottom = dd.idxmin()
    peak = eq.loc[:bottom].idxmax()
    rec = eq.loc[bottom:]
    recovered = rec[rec >= eq.loc[peak]]
    end = recovered.index[0] if len(recovered) else None
    print(f"  {label:<12} {dd.min():>7.2%}   пик {peak.date()}  дно {bottom.date()}"
          + (f"  восстановление {end.date()}" if end is not None else "  не восстановилась"))
    out[label] = {"max_dd": float(dd.min()), "peak": str(peak.date()),
                  "bottom": str(bottom.date()),
                  "recovered": str(end.date()) if end is not None else None}
    return peak, bottom


print("\nМАКСИМАЛЬНАЯ ПРОСАДКА")
p1, b1 = dd_info(r.equity, "strategy")
p2, b2 = dd_info(r.benchmark, "benchmark")

print("\nБЫЛА ЛИ СТРАТЕГИЯ В РЫНКЕ ВО ВРЕМЯ ОБВАЛА")
sig = rsi_signal(df["close"], P).shift(1).fillna(0)
win = sig.loc[p2:b2]
out["in_market_during_crash"] = float(win.mean())
out["crash_window"] = [str(p2.date()), str(b2.date())]
print(f"  период {p2.date()} — {b2.date()}: в рынке {win.mean():.1%} времени")

print("\nСДЕЛКИ 2007–2010")
t = r.trades.copy()
trades = []
if len(t):
    t["entry"] = pd.to_datetime(t["entry"]); t["exit"] = pd.to_datetime(t["exit"])
    sel = t[(t["entry"] >= "2007-01-01") & (t["entry"] <= "2010-12-31")]
    for _, row in sel.iterrows():
        rec = {"entry": str(row["entry"].date()), "exit": str(row["exit"].date()),
               "bars": int(row["bars"]), "net_return": float(row["net_return"])}
        trades.append(rec)
        print(f"  вход {rec['entry']}  выход {rec['exit']}  {rec['bars']:>4} дней"
              f"  результат {rec['net_return']:>7.1%}")
    out["trades_2007_2010"] = trades
    out["all_trades"] = {"n": int(len(t)), "avg_bars": float(t["bars"].mean()),
                         "max_bars": int(t["bars"].max()),
                         "worst": float(t["net_return"].min()),
                         "best": float(t["net_return"].max())}
    print(f"\n  Всего сделок за 20 лет: {len(t)}")
    print(f"  Средняя длина сделки: {t['bars'].mean():.0f} торговых дней")
    print(f"  Самая длинная: {t['bars'].max():.0f} дней")
    print(f"  Худшая сделка: {t['net_return'].min():.1%}")
    print(f"  Лучшая сделка: {t['net_return'].max():.1%}")

print("\nКОГДА RSI ОПУСКАЛСЯ НИЖЕ 30")
ind = rsi(df["close"], P.period)
below = ind[ind < P.oversold]
by_year = {int(k): int(v) for k, v in below.groupby(below.index.year).size().items()}
out["rsi_below_days"] = int(len(below))
out["rsi_total_days"] = int(len(ind))
out["rsi_below_by_year"] = by_year
print(f"  всего дней: {len(below)} из {len(ind)}")
print(f"  по годам: {by_year}")

with open("episode2_verify.json", "w") as f:
    json.dump(out, f, indent=2)
print("\nСохранено: episode2_verify.json")
