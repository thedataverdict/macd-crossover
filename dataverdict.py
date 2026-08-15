"""
Data Verdict — backtest engine
Episode 1: MACD crossover

Design rules (these are the point of the channel, do not remove):
  1. Signals are computed on the CLOSE, trades execute on the NEXT OPEN.
     No look-ahead. Ever.
  2. Every trade pays commission and slippage. No exceptions.
  3. Benchmark is always buy & hold of the same instrument.
  4. Nothing is optimised on the same data it is reported on.

MIT licence. Run it, break it, tell me what I got wrong.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import numpy as np
import pandas as pd

import verdict as verdict_rule


# ----------------------------------------------------------------------------
# Configuration
# ----------------------------------------------------------------------------

@dataclass
class Costs:
    """Transaction costs. Applied on BOTH entry and exit."""
    commission_per_share: float = 0.005   # USD
    slippage_bps: float = 5.0             # basis points of trade price

    def round_trip_bps(self, price: float) -> float:
        comm_bps = (self.commission_per_share / price) * 10_000.0
        return 2.0 * (comm_bps + self.slippage_bps)


@dataclass
class MacdParams:
    fast: int = 12
    slow: int = 26
    signal: int = 9

    def label(self) -> str:
        return f"{self.fast}/{self.slow}/{self.signal}"


@dataclass
class RsiParams:
    period: int = 14
    oversold: int = 30
    overbought: int = 70

    def label(self) -> str:
        return f"{self.period}/{self.oversold}-{self.overbought}"


@dataclass
class Result:
    name: str
    equity: pd.Series
    benchmark: pd.Series
    trades: pd.DataFrame
    stats: dict = field(default_factory=dict)

    def __repr__(self) -> str:
        s = self.stats
        return (f"<Result {self.name}: CAGR {s.get('cagr', float('nan')):.2%}  "
                f"bench {s.get('bench_cagr', float('nan')):.2%}  "
                f"trades {s.get('n_trades', 0)}>")


# ----------------------------------------------------------------------------
# Indicator
# ----------------------------------------------------------------------------

def macd(close: pd.Series, p: MacdParams) -> pd.DataFrame:
    ema_fast = close.ewm(span=p.fast, adjust=False).mean()
    ema_slow = close.ewm(span=p.slow, adjust=False).mean()
    line = ema_fast - ema_slow
    sig = line.ewm(span=p.signal, adjust=False).mean()
    return pd.DataFrame({"macd": line, "signal": sig, "hist": line - sig})


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """Wilder's RSI. Smoothing is EWM with alpha = 1/period, as in the original."""
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return (100.0 - 100.0 / (1.0 + rs)).fillna(50.0)


def rsi_signal(close: pd.Series, p: RsiParams) -> pd.Series:
    """Classic mean reversion: enter below oversold, exit above overbought.

    Position is held between the two thresholds — this is how the rule is
    actually taught, and it is not the same as "long whenever RSI < 30".
    """
    r = rsi(close, p.period)
    sig = pd.Series(np.nan, index=close.index)
    sig[r < p.oversold] = 1.0
    sig[r > p.overbought] = 0.0
    return sig.ffill().fillna(0.0).astype(int)


# ----------------------------------------------------------------------------
# Core engine
# ----------------------------------------------------------------------------

def run_single(
    df: pd.DataFrame,
    p: MacdParams = MacdParams(),
    costs: Costs = Costs(),
    long_only: bool = True,
    trend_filter: bool = False,
    trend_window: int = 200,
    name: str = "MACD",
    signal_fn=None,
) -> Result:
    """
    df must have columns: open, close  (already split/dividend adjusted).

    Position for bar t is decided by the signal at bar t-1 close,
    and is entered at the open of bar t. This is the whole no-look-ahead rule.
    """
    required = {"open", "close"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"df is missing columns: {sorted(missing)}")
    if df.isna().any().any():
        df = df.dropna()
    if len(df) < getattr(p, "slow", 0) + getattr(p, "signal", 0) + getattr(p, "period", 0) * 2 + 5:
        raise ValueError("not enough bars for these parameters")

    close = df["close"]
    open_ = df["open"]

    if signal_fn is None:
        ind = macd(close, p)
        raw_signal = (ind["macd"] > ind["signal"]).astype(int)
    else:
        raw_signal = signal_fn(close).astype(int)

    if trend_filter:
        sma = close.rolling(trend_window).mean()
        raw_signal = raw_signal.where(close > sma, 0)

    if not long_only:
        raw_signal = raw_signal * 2 - 1

    # THE line that matters: yesterday's signal drives today's position.
    position = raw_signal.shift(1).fillna(0)

    # Warm-up: no trading until the slow EMA and the signal EMA are meaningful.
    warmup = getattr(p, "slow", 0) + getattr(p, "signal", 0) + getattr(p, "period", 0) * 2
    position.iloc[:warmup] = 0

    # Bar return, open-to-open, is what a position actually earns when
    # entries and exits both happen at the open.
    open_ret = open_.pct_change().shift(-1).fillna(0.0)

    gross = position * open_ret

    turns = position.diff().abs().fillna(0.0)
    one_way_bps = (costs.commission_per_share / open_.replace(0, np.nan)) * 10_000.0 \
        + costs.slippage_bps
    cost_drag = turns * (one_way_bps.fillna(0.0) / 10_000.0)

    net = gross - cost_drag

    equity = (1.0 + net).cumprod()
    equity.iloc[0] = 1.0
    bench = (1.0 + open_ret).cumprod()
    bench.iloc[0] = 1.0

    trades = _extract_trades(position, open_, costs)
    stats = _stats(equity, bench, net, position, trades, df.index)
    stats["params"] = p.label()
    stats["trend_filter"] = trend_filter

    return Result(name=name, equity=equity, benchmark=bench, trades=trades, stats=stats)


def _extract_trades(position: pd.Series, price: pd.Series, costs: Costs) -> pd.DataFrame:
    pos = position.values
    idx = position.index
    rows = []
    entry_i = None
    for i in range(1, len(pos)):
        if pos[i] != 0 and pos[i - 1] == 0:
            entry_i = i
        elif pos[i] == 0 and pos[i - 1] != 0 and entry_i is not None:
            p_in, p_out = price.iloc[entry_i], price.iloc[i]
            gross = (p_out / p_in - 1.0) * np.sign(pos[i - 1])
            fee = costs.round_trip_bps((p_in + p_out) / 2.0) / 10_000.0
            rows.append({
                "entry": idx[entry_i], "exit": idx[i],
                "bars": i - entry_i,
                "gross_return": gross,
                "net_return": gross - fee,
            })
            entry_i = None
    if entry_i is not None:
        p_in, p_out = price.iloc[entry_i], price.iloc[-1]
        gross = (p_out / p_in - 1.0) * np.sign(pos[entry_i])
        fee = costs.round_trip_bps((p_in + p_out) / 2.0) / 10_000.0
        rows.append({
            "entry": idx[entry_i], "exit": idx[-1],
            "bars": len(pos) - 1 - entry_i,
            "gross_return": gross, "net_return": gross - fee,
        })
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------
# Metrics
# ----------------------------------------------------------------------------

def _cagr(equity: pd.Series, index: pd.DatetimeIndex) -> float:
    years = (index[-1] - index[0]).days / 365.25
    if years <= 0 or equity.iloc[-1] <= 0:
        return float("nan")
    return equity.iloc[-1] ** (1.0 / years) - 1.0


def _max_dd(equity: pd.Series) -> float:
    return float((equity / equity.cummax() - 1.0).min())


def _stats(equity, bench, net, position, trades, index) -> dict:
    ann = 252.0
    vol = float(net.std() * np.sqrt(ann))
    wins = trades["net_return"] > 0 if len(trades) else pd.Series(dtype=bool)
    gross_win = float(trades.loc[trades["net_return"] > 0, "net_return"].sum()) if len(trades) else 0.0
    gross_loss = float(-trades.loc[trades["net_return"] <= 0, "net_return"].sum()) if len(trades) else 0.0

    return {
        "cagr": _cagr(equity, index),
        "bench_cagr": _cagr(bench, index),
        "max_dd": _max_dd(equity),
        "bench_max_dd": _max_dd(bench),
        "vol": vol,
        "sharpe": float(net.mean() * ann / (net.std() * np.sqrt(ann))) if net.std() > 0 else float("nan"),
        "n_trades": int(len(trades)),
        "win_rate": float(wins.mean()) if len(trades) else float("nan"),
        "profit_factor": (gross_win / gross_loss) if gross_loss > 0 else float("inf"),
        "exposure": float((position != 0).mean()),
        "total_return": float(equity.iloc[-1] - 1.0),
        "bench_total_return": float(bench.iloc[-1] - 1.0),
    }


# ----------------------------------------------------------------------------
# Portfolio across many tickers
# ----------------------------------------------------------------------------

def run_portfolio(data: dict, p=MacdParams(), costs=Costs(), **kw) -> Result:
    """Equal-weight across tickers. data: {ticker: df(open, close)}"""
    curves, all_trades, per_ticker = {}, [], {}
    for tic, df in data.items():
        try:
            r = run_single(df, p=p, costs=costs, name=tic, **kw)
        except ValueError:
            continue
        curves[tic] = r.equity.pct_change().fillna(0.0)
        t = r.trades.copy()
        if len(t):
            t["ticker"] = tic
            all_trades.append(t)
        per_ticker[tic] = r
    if not curves:
        raise ValueError("no ticker produced a result")

    port_ret = pd.DataFrame(curves).mean(axis=1)
    bench_ret = pd.DataFrame(
        {t: r.benchmark.pct_change().fillna(0.0) for t, r in per_ticker.items()}
    ).mean(axis=1)

    equity = (1 + port_ret).cumprod()
    bench = (1 + bench_ret).cumprod()
    trades = pd.concat(all_trades, ignore_index=True) if all_trades else pd.DataFrame()
    stats = _stats(equity, bench, port_ret, port_ret.ne(0).astype(int), trades, equity.index)
    stats["params"] = p.label()
    stats["n_tickers"] = len(per_ticker)
    return Result(name=f"portfolio[{len(per_ticker)}]", equity=equity,
                  benchmark=bench, trades=trades, stats=stats)


# ----------------------------------------------------------------------------
# Stress tests
# ----------------------------------------------------------------------------

def by_period(df, freq="10YE", **kw) -> pd.DataFrame:
    rows = []
    for label, chunk in df.groupby(pd.Grouper(freq=freq)):
        if len(chunk) < 300:
            continue
        try:
            r = run_single(chunk, **kw)
        except ValueError:
            continue
        rows.append({"period": str(label.date()), "cagr": r.stats["cagr"],
                     "bench_cagr": r.stats["bench_cagr"],
                     "delta": r.stats["cagr"] - r.stats["bench_cagr"],
                     "n_trades": r.stats["n_trades"]})
    return pd.DataFrame(rows)


def by_regime(df, window=200, **kw) -> pd.DataFrame:
    """Split bars into trending vs choppy by |price/SMA - 1|."""
    close = df["close"]
    sma = close.rolling(window).mean()
    strength = (close / sma - 1.0).abs()
    cut = strength.median()
    out = []
    for label, mask in [("trending", strength > cut), ("choppy", strength <= cut)]:
        sub = df[mask.fillna(False)]
        if len(sub) < 300:
            continue
        try:
            r = run_single(sub, **kw)
        except ValueError:
            continue
        out.append({"regime": label, "cagr": r.stats["cagr"],
                    "bench_cagr": r.stats["bench_cagr"],
                    "n_trades": r.stats["n_trades"],
                    "win_rate": r.stats["win_rate"]})
    return pd.DataFrame(out)


def param_grid(df, fasts=range(5, 21, 3), slows=range(20, 51, 5),
               signals=(5, 9, 13), costs=Costs(), **kw) -> pd.DataFrame:
    rows = []
    for f in fasts:
        for s in slows:
            if f >= s:
                continue
            for sig in signals:
                try:
                    r = run_single(df, p=MacdParams(f, s, sig), costs=costs, **kw)
                except ValueError:
                    continue
                rows.append({"fast": f, "slow": s, "signal": sig,
                             "cagr": r.stats["cagr"],
                             "delta_vs_bench": r.stats["cagr"] - r.stats["bench_cagr"],
                             "max_dd": r.stats["max_dd"],
                             "n_trades": r.stats["n_trades"]})
    return pd.DataFrame(rows).sort_values("cagr", ascending=False).reset_index(drop=True)


def to_weekly(df: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({
        "open": df["open"].resample("W-FRI").first(),
        "close": df["close"].resample("W-FRI").last(),
    }).dropna()


# ----------------------------------------------------------------------------
# Reporting
# ----------------------------------------------------------------------------

def report(r: Result) -> str:
    s = r.stats
    pf = s["profit_factor"]
    lines = [
        "=" * 62,
        f"  {r.name}   params {s.get('params','-')}"
        + ("   [200-DMA filter]" if s.get("trend_filter") else ""),
        "=" * 62,
        f"  CAGR                {s['cagr']:>9.2%}   buy & hold {s['bench_cagr']:>8.2%}",
        f"  Total return        {s['total_return']:>9.1%}   buy & hold {s['bench_total_return']:>8.1%}",
        f"  Max drawdown        {s['max_dd']:>9.2%}   buy & hold {s['bench_max_dd']:>8.2%}",
        f"  Volatility (ann.)   {s['vol']:>9.2%}",
        f"  Sharpe              {s['sharpe']:>9.2f}",
        f"  Profit factor       {pf:>9.2f}" if np.isfinite(pf) else "  Profit factor           inf",
        f"  Win rate            {s['win_rate']:>9.2%}",
        f"  Trades              {s['n_trades']:>9,}",
        f"  Time in market      {s['exposure']:>9.1%}",
        "-" * 62,
        verdict_rule.explain(_verdict(s)),
        "=" * 62,
    ]
    return "\n".join(lines)


def _verdict(s: dict):
    """Правило v2 — две оси: доходность и доходность на единицу просадки.

    Определение живёт в verdict.py, чтобы движки не могли разойтись.
    Правило v1 судило по одной цифре (CAGR) и ломалось на стратегиях,
    которые меняют доходность на снижение риска. См. verdict.py.
    """
    return verdict_rule.decide(s["cagr"], s["bench_cagr"],
                               s["max_dd"], s["bench_max_dd"])
