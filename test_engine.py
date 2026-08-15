"""Проверка механики движка. Данные синтетические — проверяется корректность кода, не рынок."""
import numpy as np, pandas as pd
import dataverdict as dv
from dataverdict import (run_single, run_portfolio, macd, report, to_weekly,
                         by_period, by_regime, param_grid, MacdParams, Costs)

FAIL = []
def check(name, cond, extra=""):
    print(("  OK   " if cond else "  FAIL ") + name + ("  " + extra if extra else ""))
    if not cond: FAIL.append(name)

def gbm(n=5000, mu=0.08, sig=0.18, seed=0, start="2005-01-03"):
    rng = np.random.default_rng(seed)
    dt = 1/252
    r = rng.normal((mu-0.5*sig**2)*dt, sig*np.sqrt(dt), n)
    close = 100*np.exp(np.cumsum(r))
    idx = pd.bdate_range(start, periods=n)
    op = np.r_[close[0], close[:-1]] * (1 + rng.normal(0, 0.001, n))
    return pd.DataFrame({"open": op, "close": close}, index=idx)

df = gbm()
free = Costs(0.0, 0.0)

print("\n[1] Базовый прогон")
r = run_single(df)
print(report(r))
check("equity положительна", (r.equity > 0).all())
check("сделки есть", r.stats["n_trades"] > 20, f"n={r.stats['n_trades']}")
check("exposure в [0,1]", 0 <= r.stats["exposure"] <= 1)

print("\n[2] НЕТ LOOK-AHEAD — главный тест")
k = 3000
d2 = df.copy()
d2.iloc[k, d2.columns.get_loc("close")] *= 1.5   # ломаем цену закрытия на баре k
r0 = run_single(df, costs=free)
r2 = run_single(d2, costs=free)
same_before = np.allclose(r0.equity.iloc[:k+1].values, r2.equity.iloc[:k+1].values)
diff_after  = not np.allclose(r0.equity.iloc[k+2:].values, r2.equity.iloc[k+2:].values)
check("изменение close[k] НЕ влияет на equity до бара k включительно", same_before)
check("изменение close[k] влияет на позиции после бара k", diff_after)

d3 = df.copy()
d3.iloc[-1, d3.columns.get_loc("close")] *= 2.0
r3 = run_single(d3, costs=free)
check("последний close не влияет на результат вообще",
      np.allclose(r0.equity.values, r3.equity.values))

print("\n[3] Издержки всегда ухудшают результат")
r_free = run_single(df, costs=free)
r_cost = run_single(df, costs=Costs(0.005, 5.0))
check("с издержками хуже", r_cost.stats["cagr"] < r_free.stats["cagr"],
      f"{r_cost.stats['cagr']:.3%} < {r_free.stats['cagr']:.3%}")
check("нулевые издержки = нулевой штраф",
      abs(run_single(df, costs=Costs(0,0)).stats["cagr"] - r_free.stats["cagr"]) < 1e-12)

print("\n[4] Больше сделок = больше просадка на издержках")
fast = run_single(df, p=MacdParams(3, 8, 3), costs=Costs(0.005, 5.0))
slow = run_single(df, p=MacdParams(20, 60, 15), costs=Costs(0.005, 5.0))
fast_f = run_single(df, p=MacdParams(3, 8, 3), costs=free)
slow_f = run_single(df, p=MacdParams(20, 60, 15), costs=free)
drag_fast = fast_f.stats["cagr"] - fast.stats["cagr"]
drag_slow = slow_f.stats["cagr"] - slow.stats["cagr"]
check("быстрые параметры дают больше сделок", fast.stats["n_trades"] > slow.stats["n_trades"],
      f"{fast.stats['n_trades']} vs {slow.stats['n_trades']}")
check("и больше потерь на издержках", drag_fast > drag_slow,
      f"{100*drag_fast:.2f} п.п. vs {100*drag_slow:.2f} п.п.")

print("\n[5] Метрики на детерминированном ряде")
n = 1000
idx = pd.bdate_range("2010-01-04", periods=n)
line = np.linspace(100, 200, n)
up = pd.DataFrame({"open": line, "close": line}, index=idx)
r_up = run_single(up, costs=free)
check("на монотонном росте просадка бенчмарка = 0", r_up.stats["bench_max_dd"] > -1e-9,
      f"{r_up.stats['bench_max_dd']:.2e}")
check("бенчмарк ~ +100%", abs(r_up.stats["bench_total_return"] - 1.0) < 0.01,
      f"{r_up.stats['bench_total_return']:.4f}")
yrs = (idx[-1]-idx[0]).days/365.25
check("CAGR бенчмарка сходится с формулой",
      abs(r_up.stats["bench_cagr"] - (2.0**(1/yrs)-1)) < 0.01)

print("\n[6] Фильтр по 200-дневной")
a = run_single(df, trend_filter=False).stats["exposure"]
b = run_single(df, trend_filter=True).stats["exposure"]
check("фильтр снижает время в рынке", b < a, f"{b:.1%} < {a:.1%}")

print("\n[7] Недельные бары")
w = to_weekly(df)
rw = run_single(w)
check("недельных сделок меньше дневных", rw.stats["n_trades"] < r.stats["n_trades"],
      f"{rw.stats['n_trades']} vs {r.stats['n_trades']}")

print("\n[8] Стресс-тесты")
per  = by_period(df)
reg  = by_regime(df)
grid = param_grid(df, fasts=range(5,15,4), slows=range(20,41,10), signals=(9,))
check("by_period вернул строки", len(per) > 0, f"{len(per)}")
check("by_regime вернул обе группы", len(reg) == 2, f"{len(reg)}")
check("param_grid отсортирован по убыванию CAGR",
      grid["cagr"].is_monotonic_decreasing, f"{len(grid)} комбинаций")

print("\n[9] Портфель")
data = {f"T{i}": gbm(2000, seed=i) for i in range(6)}
rp = run_portfolio(data)
check("посчитаны все тикеры", rp.stats["n_tickers"] == 6)
check("сделок больше, чем в одном тикере", rp.stats["n_trades"] > 100, f"{rp.stats['n_trades']}")

print("\n[10] Вердикт — правило v2, две оси")
import verdict as V

# хуже по доходности и хуже по риску
s_lose = dict(cagr=0.02, bench_cagr=0.09, max_dd=-0.4, bench_max_dd=-0.3)
# лучше по доходности, но просадка глубже
s_worth = dict(cagr=0.11, bench_cagr=0.09, max_dd=-0.45, bench_max_dd=-0.3)
# лучше по обеим осям
s_works = dict(cagr=0.11, bench_cagr=0.09, max_dd=-0.2, bench_max_dd=-0.3)
check("хуже по обеим осям -> DOESN'T WORK", dv._verdict(s_lose).label == V.DOESNT_WORK)
check("доходнее, но просадка глубже -> NOT WORTH IT",
      dv._verdict(s_worth).label == V.NOT_WORTH_IT)
check("лучше по обеим осям -> WORKS", dv._verdict(s_works).label == V.WORKS)

# Ради этого случая правило и переписывалось: доходность ниже бенчмарка,
# но просадка вдвое меньше. Правило v1 называло это DOESN'T WORK.
s_trade = dict(cagr=0.082, bench_cagr=0.102, max_dd=-0.241, bench_max_dd=-0.508)
check("меньше доходность, вдвое меньше просадка -> NOT WORTH IT",
      dv._verdict(s_trade).label == V.NOT_WORTH_IT,
      f"доход/просадка {V.romad(0.082, -0.241):.2f} против {V.romad(0.102, -0.508):.2f}")

# Порог значимости: разница в пределах шума не должна давать вердикт «работает»
s_noise = dict(cagr=0.0902, bench_cagr=0.09, max_dd=-0.301, bench_max_dd=-0.3)
check("разница в пределах порога -> DOESN'T WORK", dv._verdict(s_noise).label == V.DOESNT_WORK)

# Правило должно быть одним и тем же в обоих движках
import momentum as mom
check("движки судят по одному правилу",
      mom.verdict(s_trade).label == dv._verdict(s_trade).label)

print("\n[11] Валидация входных данных")
for name, fn in [
    ("нет колонки open", lambda: run_single(pd.DataFrame({"close":[1,2,3]}, index=pd.bdate_range("2020-01-01",periods=3)))),
    ("слишком мало баров", lambda: run_single(df.head(10))),
]:
    try:
        fn(); ok = False
    except ValueError:
        ok = True
    check(name + " -> ValueError", ok)

print("\n" + "="*56)
print("ПРОВАЛЕНО: " + (", ".join(FAIL) if FAIL else "ничего"))
