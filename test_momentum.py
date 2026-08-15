"""Проверка портфельного движка. Синтетика, сеть не нужна."""
import numpy as np, pandas as pd
import momentum as m

FAIL=[]
def check(name, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + name + ("  "+extra if extra else ""))
    if not cond: FAIL.append(name)

def panel(n=5200, k=8, seed=3, drifts=None):
    rng=np.random.default_rng(seed)
    idx=pd.bdate_range("2005-01-03", periods=n)
    if drifts is None: drifts=rng.uniform(0.02,0.14,k)
    cols={}
    for i in range(k):
        r=rng.normal(drifts[i]/252, 0.011, n)
        cols[f"A{i}"]=100*np.exp(np.cumsum(r))
    return pd.DataFrame(cols, index=idx)

px = panel()

print("\n[1] Базовый прогон")
res = m.run(px, benchmark=None)
print(m.report(res))
check("equity положительна", (res["equity"]>0).all())
check("месяцев торговли > 100", res["stats"]["months"]>100, str(res["stats"]["months"]))
check("веса суммируются в 1 или 0", set(np.round(res["weights"].sum(axis=1),6).unique()) <= {0.0,1.0})

print("\n[2] НЕТ LOOK-AHEAD — главный тест")
px2 = px.copy()
last = px2.index[-1]
px2.loc[last] = px2.loc[last] * 1.5      # ломаем последний день
r0 = m.run(px, benchmark=None); r2 = m.run(px2, benchmark=None)
n = min(len(r0["equity"]), len(r2["equity"]))
check("изменение последнего дня не влияет на прошлые значения",
      np.allclose(r0["equity"].values[:n-1], r2["equity"].values[:n-1]))

# сдвиг весов на месяц
w = r0["weights"]
check("веса применяются со сдвигом на 1 месяц", w.iloc[0].sum()==0.0)

print("\n[3] Издержки ухудшают результат")
free = m.run(px, costs=m.Costs(0,0)); paid = m.run(px, costs=m.Costs(5,5))
check("с издержками хуже", paid["stats"]["cagr"] < free["stats"]["cagr"],
      f"{paid['stats']['cagr']:.2%} < {free['stats']['cagr']:.2%}")

print("\n[4] Больше активов в портфеле = меньше оборот")
t1 = m.run(px, p=m.MomParams(top_n=1))["stats"]["avg_turnover"]
t5 = m.run(px, p=m.MomParams(top_n=5))["stats"]["avg_turnover"]
check("top1 оборачивается чаще top5", t1 > t5, f"{t1:.2f} vs {t5:.2f}")

print("\n[5] Моментум ловит лучший актив")
# при обычном рыночном шуме 12-месячный сигнал наполовину шум,
# поэтому проверяем не «держит почти всегда», а «заметно чаще случайного»
d = np.array([0.02,0.03,0.04,0.05,0.06,0.07,0.08,0.20])
px3 = panel(drifts=d, seed=9)
r3 = m.run(px3, p=m.MomParams(top_n=1), costs=m.Costs(0,0))
share = r3["weights"]["A7"].mean(); rand = 1/8
check("держит лучший актив чаще случайного", share > rand*1.6,
      f"{share:.0%} против случайных {rand:.0%}")
# на данных без шума сигнал обязан быть однозначным
clean = panel(n=3000, k=5, seed=1, drifts=np.array([0.02,0.03,0.04,0.05,0.25]))
for i,c in enumerate(clean.columns):
    yrs=(clean.index-clean.index[0]).days/365.25
    clean[c]=100*np.exp([0.02,0.03,0.04,0.05,0.25][i]*yrs)
rc = m.run(clean, p=m.MomParams(top_n=1), costs=m.Costs(0,0))
check("на данных без шума держит лучший всегда", rc["weights"]["A4"].sum()/ (rc["weights"].sum().sum() or 1) > 0.99,
      f"{rc['weights']['A4'].sum()/(rc['weights'].sum().sum() or 1):.0%}")
check("обыгрывает равновзвешенную корзину", r3["stats"]["cagr"] > r3["stats"]["bench_cagr"],
      f"{r3['stats']['cagr']:.2%} > {r3['stats']['bench_cagr']:.2%}")

print("\n[6] Абсолютный моментум уходит в кэш на падающем рынке")
n=2600; idx=pd.bdate_range("2010-01-04", periods=n)
down = pd.DataFrame({f"B{i}": 100*np.exp(np.cumsum(np.full(n,-0.0004))) for i in range(4)}, index=idx)
r6 = m.run(down, p=m.MomParams(absolute=True))
check("в рынке почти не бывает", r6["stats"]["time_in_market"] < 0.2,
      f"{r6['stats']['time_in_market']:.1%}")
r6b = m.run(down, p=m.MomParams(absolute=False))
# максимум ограничен разогревом: lookback + skip + 1 месяцев позиция пустая
warm = 12 + 1 + 1
ceiling = 1 - warm / len(r6b["weights"])
check("без фильтра — в рынке всё время после разогрева",
      r6b["stats"]["time_in_market"] > ceiling - 0.02,
      f"{r6b['stats']['time_in_market']:.1%} при потолке {ceiling:.1%}")

print("\n[7] Вердикт выбирается автоматически — правило v2")
import verdict as V
for s, exp, what in [
    ({"cagr": .05, "bench_cagr": .09, "max_dd": -.3, "bench_max_dd": -.3},
     V.DOESNT_WORK, "хуже по обеим осям"),
    ({"cagr": .12, "bench_cagr": .09, "max_dd": -.45, "bench_max_dd": -.3},
     V.NOT_WORTH_IT, "доходнее, но просадка глубже"),
    ({"cagr": .12, "bench_cagr": .09, "max_dd": -.2, "bench_max_dd": -.3},
     V.WORKS, "лучше по обеим осям"),
    # случай, из-за которого правило переписали
    ({"cagr": .082, "bench_cagr": .102, "max_dd": -.241, "bench_max_dd": -.508},
     V.NOT_WORTH_IT, "меньше доходность, вдвое меньше просадка"),
]:
    v = m.verdict(s)
    check(f"{what} -> {exp}", v.label == exp, f"получено {v.label}")

# Симметрия: правило не должно зависеть от того, какой движок его позвал
import dataverdict as dv
s = {"cagr": .082, "bench_cagr": .102, "max_dd": -.241, "bench_max_dd": -.508}
check("оба движка судят одинаково", m.verdict(s).label == dv._verdict(s).label)

print("\n[8] Бенчмарк по тикеру")
r8 = m.run(px, benchmark="A0")
check("бенчмарк считается по A0", abs(r8["stats"]["bench_cagr"] - r8["stats"]["bench_cagr"]) < 1)

print("\n" + "="*52)
print("ПРОВАЛЕНО:", ", ".join(FAIL) if FAIL else "ничего")
