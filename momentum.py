"""
Data Verdict — портфельный движок для кросс-секционного моментума.

Отличается от dataverdict.py тем, что работает с корзиной инструментов:
раз в месяц ранжирует их по прошлой доходности и держит верхнюю часть.

Правила те же, что и везде на канале:
  1. Сигнал считается на закрытии последнего дня месяца.
     Позиция держится ВЕСЬ следующий месяц. Никакого заглядывания вперёд.
  2. Каждая перекладка платит комиссию и слиппедж — с оборота.
  3. Бенчмарк всегда рядом.

MIT licence.
"""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
import pandas as pd

import verdict as _verdict


@dataclass
class MomParams:
    lookback: int = 12      # месяцев в окне
    skip: int = 1           # сколько последних месяцев выбросить (12-1)
    top_n: int = 3          # сколько активов держать
    absolute: bool = False  # держать только те, у кого моментум > 0, иначе кэш

    def label(self) -> str:
        s = f"{self.lookback}-{self.skip}, top {self.top_n}"
        return s + ", abs" if self.absolute else s


@dataclass
class Costs:
    commission_bps: float = 5.0    # на оборот, в базисных пунктах
    slippage_bps: float = 5.0

    @property
    def per_turnover(self) -> float:
        return (self.commission_bps + self.slippage_bps) / 10_000.0


def monthly_closes(prices: pd.DataFrame) -> pd.DataFrame:
    """Последняя цена каждого месяца."""
    return prices.resample("ME").last().dropna(how="all")


def momentum_score(mc: pd.DataFrame, p: MomParams) -> pd.DataFrame:
    """
    Доходность за окно lookback месяцев, исключая последние skip месяцев.

    Для 12-1: цена месяц назад / цена 13 месяцев назад − 1.
    Последний месяц выбрасывается из-за краткосрочного разворота — так
    определён классический моментум в литературе.
    """
    end = mc.shift(p.skip)
    start = mc.shift(p.lookback + p.skip)
    return end / start - 1.0


def run(prices: pd.DataFrame, p: MomParams = MomParams(), costs: Costs = Costs(),
        benchmark: str | None = None) -> dict:
    """prices: дневные цены, колонки — тикеры. Возвращает словарь с результатами."""
    prices = prices.dropna(how="all")
    mc = monthly_closes(prices)
    score = momentum_score(mc, p)

    # веса на каждый месяц: равные доли среди top_n лучших
    weights = pd.DataFrame(0.0, index=mc.index, columns=mc.columns)
    for dt in score.index:
        row = score.loc[dt].dropna()
        if p.absolute:
            row = row[row > 0]
        if row.empty:
            continue
        winners = row.nlargest(min(p.top_n, len(row))).index
        weights.loc[dt, winners] = 1.0 / len(winners)

    # ключевая строка: веса, посчитанные на конец месяца t,
    # применяются к доходностям месяца t+1
    applied = weights.shift(1).fillna(0.0)

    mret = mc.pct_change().fillna(0.0)
    gross = (applied * mret).sum(axis=1)

    turnover = (applied - applied.shift(1).fillna(0.0)).abs().sum(axis=1)
    net = gross - turnover * costs.per_turnover

    warm = p.lookback + p.skip + 1
    net.iloc[:warm] = 0.0
    gross.iloc[:warm] = 0.0

    equity = (1 + net).cumprod()

    if benchmark and benchmark in mc.columns:
        bret = mc[benchmark].pct_change().fillna(0.0)
    else:
        bret = mret.mean(axis=1)          # равновзвешенная корзина
    bret.iloc[:warm] = 0.0
    bench = (1 + bret).cumprod()

    return {
        "equity": equity, "benchmark": bench, "weights": applied,
        "net": net, "gross": gross, "turnover": turnover,
        "stats": _stats(equity, bench, net, applied, turnover, p),
    }


def _cagr(eq: pd.Series) -> float:
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    return eq.iloc[-1] ** (1 / yrs) - 1 if yrs > 0 and eq.iloc[-1] > 0 else float("nan")


def _mdd(eq: pd.Series) -> float:
    return float((eq / eq.cummax() - 1).min())


def _stats(eq, bench, net, w, turnover, p) -> dict:
    ann = 12.0
    active = net[net != 0]
    return {
        "params": p.label(),
        "cagr": _cagr(eq), "bench_cagr": _cagr(bench),
        "max_dd": _mdd(eq), "bench_max_dd": _mdd(bench),
        "vol": float(net.std() * np.sqrt(ann)),
        "sharpe": float(net.mean() * ann / (net.std() * np.sqrt(ann))) if net.std() > 0 else float("nan"),
        "months": int(len(active)),
        "win_months": float((active > 0).mean()) if len(active) else float("nan"),
        "avg_turnover": float(turnover[turnover.index >= net[net != 0].index.min()].mean())
                        if len(active) else float("nan"),
        "total_return": float(eq.iloc[-1] - 1),
        "bench_total_return": float(bench.iloc[-1] - 1),
        "time_in_market": float((w.sum(axis=1) > 0).mean()),
    }


def verdict(s: dict):
    """Правило v2 — две оси. Целиком в verdict.py."""
    return _verdict.decide(s["cagr"], s["bench_cagr"],
                           s["max_dd"], s["bench_max_dd"])


def report(res: dict, name: str = "Momentum") -> str:
    s = res["stats"]
    return "\n".join([
        "=" * 64,
        f"  {name}   {s['params']}",
        "=" * 64,
        f"  CAGR                {s['cagr']:>9.2%}   benchmark {s['bench_cagr']:>8.2%}",
        f"  Total return        {s['total_return']:>9.1%}   benchmark {s['bench_total_return']:>8.1%}",
        f"  Max drawdown        {s['max_dd']:>9.2%}   benchmark {s['bench_max_dd']:>8.2%}",
        f"  Volatility (ann.)   {s['vol']:>9.2%}",
        f"  Sharpe              {s['sharpe']:>9.2f}",
        f"  Months traded       {s['months']:>9}",
        f"  Positive months     {s['win_months']:>9.1%}",
        f"  Avg monthly turnover{s['avg_turnover']:>9.2f}",
        f"  Time in market      {s['time_in_market']:>9.1%}",
        "-" * 64,
        _verdict.explain(verdict(s)),
        "=" * 64,
    ])
