"""
Data Verdict — Episode 3: cross-sectional momentum 12-1

    pip install yfinance pandas numpy matplotlib
    python run_episode3.py

Печатает все цифры для сценария + episode3_results.json
"""
import json
import warnings
import numpy as np
import pandas as pd

import momentum as m

warnings.filterwarnings("ignore")

START, END = "2005-01-01", "2025-12-31"
BENCH = "SPY"
# корзина с длинной историей: акции США, малая капитализация, развитые и
# развивающиеся рынки, длинные и средние облигации, золото, сырьё, недвижимость
UNIVERSE = ["SPY", "QQQ", "IWM", "EFA", "EEM", "TLT", "IEF", "GLD", "DBC", "VNQ"]
COSTS = m.Costs(commission_bps=5.0, slippage_bps=5.0)
P = m.MomParams(lookback=12, skip=1, top_n=3, absolute=False)


def load(tickers):
    import yfinance as yf
    raw = yf.download(tickers, start=START, end=END, auto_adjust=True, progress=False)
    px = raw["Close"] if isinstance(raw.columns, pd.MultiIndex) else raw[["Close"]]
    if isinstance(px, pd.Series):
        px = px.to_frame()
    return px.dropna(how="all")


def pct(x):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.2%}"


def main():
    out = {}
    print("\n" + "#" * 64)
    print("#  DATA VERDICT — ВЫПУСК 3: MOMENTUM 12-1")
    print("#" * 64)

    px = load(UNIVERSE)
    ok = [c for c in UNIVERSE if c in px.columns and px[c].notna().sum() > 3000]
    px = px[ok].dropna()
    print(f"\nАктивов загружено: {len(ok)} — {', '.join(ok)}")
    print(f"Период: {px.index[0].date()} — {px.index[-1].date()}, {len(px):,} дней")
    out["universe"] = ok
    out["period"] = [str(px.index[0].date()), str(px.index[-1].date())]

    free = m.run(px, p=P, costs=m.Costs(0, 0), benchmark=BENCH)
    paid = m.run(px, p=P, costs=COSTS, benchmark=BENCH)
    print("\n" + m.report(free, "Momentum — без издержек"))
    print("\n" + m.report(paid, "Momentum — с издержками"))
    out["nocost"], out["main"] = free["stats"], paid["stats"]
    out["cost_drag_pp"] = (free["stats"]["cagr"] - paid["stats"]["cagr"]) * 100
    out["delta_pp"] = (paid["stats"]["cagr"] - paid["stats"]["bench_cagr"]) * 100

    # равновзвешенная корзина как второй бенчмарк.
    # Это и есть главный вопрос выпуска: SPY сам лежит внутри корзины,
    # поэтому сравнивать с ним ротацию по десяти активам — сравнивать
    # стратегию с одной из её же составляющих. Честный вопрос звучит так:
    # лучше ли ротация, чем владеть теми же десятью активами поровну.
    ew = m.run(px, p=P, costs=COSTS, benchmark=None)
    out["vs_equal_weight"] = ew["stats"]
    print("\n" + m.report(ew, "Momentum — против равновзвешенной корзины"))

    print("\n--- СТРЕСС-ТЕСТ 1: по периодам ---")
    rows = []
    for lo, hi, lbl in [("2005", "2009", "2005–2009"), ("2010", "2014", "2010–2014"),
                        ("2015", "2019", "2015–2019"), ("2020", "2025", "2020–2025")]:
        sub = px.loc[lo:hi]
        if len(sub) < 500:
            continue
        r = m.run(sub, p=P, costs=COSTS, benchmark=BENCH)
        rows.append({"period": lbl, "cagr": r["stats"]["cagr"],
                     "bench": r["stats"]["bench_cagr"],
                     "delta": r["stats"]["cagr"] - r["stats"]["bench_cagr"]})
        print(f"  {lbl}:  {pct(r['stats']['cagr'])}  против {pct(r['stats']['bench_cagr'])}"
              f"   ({(r['stats']['cagr']-r['stats']['bench_cagr'])*100:+.2f} п.п.)")
    out["by_period"] = rows

    print("\n--- СТРЕСС-ТЕСТ 2: обвалы ---")
    crashes = []
    for lo, hi, lbl in [("2008-01-01", "2009-06-30", "кризис 2008"),
                        ("2020-02-01", "2020-06-30", "ковид 2020"),
                        ("2022-01-01", "2022-12-31", "2022")]:
        e = paid["equity"].loc[lo:hi]; b = paid["benchmark"].loc[lo:hi]
        if len(e) < 3:
            continue
        se = float(e.iloc[-1] / e.iloc[0] - 1); sb = float(b.iloc[-1] / b.iloc[0] - 1)
        crashes.append({"window": lbl, "strategy": se, "benchmark": sb})
        print(f"  {lbl:<14} стратегия {se:>7.1%}   {BENCH} {sb:>7.1%}")
    out["crashes"] = crashes

    # В сценарии сказано, что в 2008 портфель сам ушёл в облигации и золото.
    # Это утверждение о данных, а не о теории — значит, его надо показать,
    # а не вывести из общих соображений.
    print("\n--- ЧТО ПОРТФЕЛЬ ДЕРЖАЛ В КРИЗИС (проверка утверждения блока 6) ---")
    w = paid["weights"].loc["2007-06":"2009-06"]
    held = []
    for dt, row in w.iterrows():
        names = list(row[row > 0].index)
        if names:
            held.append({"month": str(dt.date()), "holdings": names})
            print(f"  {dt.date()}   {', '.join(names)}")
    out["crisis_holdings"] = held
    defensive = {"TLT", "IEF", "GLD"}
    share = [len(defensive & set(h["holdings"])) / len(h["holdings"]) for h in held]
    late = [s for h, s in zip(held, share) if h["month"] >= "2008-06"]
    if late:
        avg = float(np.mean(late))
        out["defensive_share_late_2008"] = avg
        print(f"\n  Доля защитных активов (TLT/IEF/GLD) с июня 2008: {avg:.0%}")
        print("  Больше половины — фраза в блоке 6 верна.")
        print("  Меньше — переписать: ротация была, но не в защиту.")

    print("\n--- СТРЕСС-ТЕСТ 3: сетка параметров ---")
    grid = []
    for lb in (3, 6, 9, 12):
        for sk in (0, 1):
            for tn in (1, 2, 3, 5):
                pp = m.MomParams(lb, sk, tn)
                r = m.run(px, p=pp, costs=COSTS, benchmark=BENCH)
                grid.append({"lookback": lb, "skip": sk, "top_n": tn,
                             "cagr": r["stats"]["cagr"],
                             "delta": r["stats"]["cagr"] - r["stats"]["bench_cagr"],
                             "max_dd": r["stats"]["max_dd"],
                             "turnover": r["stats"]["avg_turnover"]})
    g = pd.DataFrame(grid).sort_values("cagr", ascending=False).reset_index(drop=True)
    g.to_csv("episode3_grid.csv", index=False)
    beat = int((g["delta"] > 0).sum())
    print(f"Комбинаций: {len(g)}   обыграли {BENCH}: {beat} ({beat/len(g):.0%})")
    print("\nТоп-5:");  print(g.head().to_string(index=False))
    print("\nХудшие 3:"); print(g.tail(3).to_string(index=False))
    out["grid"] = {"n": len(g), "n_beat": beat,
                   "best": g.iloc[0].to_dict(), "worst": g.iloc[-1].to_dict(),
                   "median_delta": float(g["delta"].median())}

    print("\n--- ВАРИАНТ: абсолютный моментум (кэш, если импульс отрицательный) ---")
    ab = m.run(px, p=m.MomParams(12, 1, 3, absolute=True), costs=COSTS, benchmark=BENCH)
    print(m.report(ab, "Momentum + absolute filter"))
    out["absolute"] = ab["stats"]

    s = out["main"]
    print("\n" + "=" * 64)
    print("  ЦИФРЫ ДЛЯ СЦЕНАРИЯ")
    print("=" * 64)
    for k, v in [
        ("CAGR с издержками", pct(s["cagr"])), ("CAGR без издержек", pct(out["nocost"]["cagr"])),
        (f"{BENCH} buy & hold", pct(s["bench_cagr"])),
        ("Разница", f"{out['delta_pp']:+.2f} п.п."),
        ("Издержки съели", f"{out['cost_drag_pp']:.2f} п.п."),
        ("Просадка", f"{pct(s['max_dd'])} против {pct(s['bench_max_dd'])}"),
        ("Sharpe", f"{s['sharpe']:.2f}"), ("Положительных месяцев", pct(s["win_months"])),
        ("Средний оборот в месяц", f"{s['avg_turnover']:.2f}"),
        ("Комбинаций в сетке", str(out["grid"]["n"])),
        ("Обыграли бенчмарк", str(out["grid"]["n_beat"])),
        ("Медианная разница в сетке", f"{out['grid']['median_delta']*100:+.2f} п.п."),
    ]:
        print(f"  {k:<26} {v}")
    print("=" * 64)

    # Два вердикта, потому что два бенчмарка. Это тема выпуска.
    import verdict as V
    e = out["vs_equal_weight"]
    v_spy = V.decide(s["cagr"], s["bench_cagr"], s["max_dd"], s["bench_max_dd"])
    v_ew = V.decide(e["cagr"], e["bench_cagr"], e["max_dd"], e["bench_max_dd"])
    out["verdicts"] = {
        "vs_spy": {"label": v_spy.label, "reason": v_spy.reason,
                   "romad": v_spy.romad, "bench_romad": v_spy.bench_romad},
        "vs_equal_weight": {"label": v_ew.label, "reason": v_ew.reason,
                            "romad": v_ew.romad, "bench_romad": v_ew.bench_romad},
    }
    print("\n" + V.explain(v_spy, "против SPY"))
    print("\n" + V.explain(v_ew, "против равновзвешенной корзины"))
    print("=" * 64)

    with open("episode3_results.json", "w") as f:
        json.dump(out, f, indent=2, default=str)
    print("\nСохранено: episode3_results.json, episode3_grid.csv")
    print("Дальше:   python recheck_verdicts.py")


if __name__ == "__main__":
    main()
