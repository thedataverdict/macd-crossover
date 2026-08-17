"""
Data Verdict — выгрузка месячных рядов выпуска 3.

    python export_series3.py

Зачем отдельный скрипт. run_episode3.py считает всё нужное, но сохраняет только
итоговые числа: episode3_results.json — это статистика, а не ряды. Графике же
нужны сами кривые: капитал по месяцам для блока 5, состав портфеля в 2008-м для
блока 6, ранги активов для блока 3.

Тянуть цены из сети на каждый прогон графики нельзя: во-первых, долго, во-вторых
yfinance может отдать чуть другие данные, и картинка разойдётся с озвученными
цифрами. Поэтому один раз выгружаем месячные закрытия в CSV, а вся графика
считается из него — офлайн и всегда одинаково.

Месячных закрытий достаточно: движок всё равно первым делом делает
resample("ME").last(), так что прогон по этому файлу даёт те же числа, что и
прогон по дневным. Скрипт это проверяет и ругается, если разошлось.

Результат: episode3_monthly.csv (около 240 строк на десять колонок)
"""
from __future__ import annotations

import json
import pathlib

import pandas as pd

import momentum as m

START, END = "2005-01-01", "2025-12-31"
UNIVERSE = ["SPY", "QQQ", "IWM", "EFA", "EEM", "TLT", "IEF", "GLD", "DBC", "VNQ"]
OUT = pathlib.Path("episode3_monthly.csv")
RESULTS = pathlib.Path("episode3_results.json")

# те же параметры, что в run_episode3.py — иначе проверка ниже бессмысленна
P = m.MomParams(lookback=12, skip=1, top_n=3, absolute=False)
COSTS = m.Costs(commission_bps=5.0, slippage_bps=5.0)


def load_daily() -> pd.DataFrame:
    import yfinance as yf
    raw = yf.download(UNIVERSE, start=START, end=END, auto_adjust=True, progress=False)
    px = raw["Close"] if isinstance(raw.columns, pd.MultiIndex) else raw[["Close"]]
    if isinstance(px, pd.Series):
        px = px.to_frame()
    ok = [c for c in UNIVERSE if c in px.columns and px[c].notna().sum() > 3000]
    return px[ok].dropna()


def main() -> int:
    print("Качаю цены...")
    daily = load_daily()
    monthly = m.monthly_closes(daily)
    print(f"  {len(daily):,} дней -> {len(monthly)} месяцев, "
          f"{daily.index[0].date()} — {daily.index[-1].date()}")

    monthly.to_csv(OUT)
    print(f"Сохранено: {OUT.resolve()}")

    # Проверка: прогон по месячным даёт то же, что по дневным.
    # Если нет — графика будет показывать одни числа, а голос называть другие,
    # и заметить это на монтаже уже невозможно.
    a = m.run(daily, p=P, costs=COSTS, benchmark="SPY")["stats"]
    b = m.run(monthly, p=P, costs=COSTS, benchmark="SPY")["stats"]
    bad = []
    for k in ("cagr", "bench_cagr", "max_dd", "bench_max_dd"):
        if abs(a[k] - b[k]) > 1e-9:
            bad.append(f"{k}: дневные {a[k]:.6f}, месячные {b[k]:.6f}")

    if RESULTS.exists():
        saved = json.load(open(RESULTS, encoding="utf-8"))["main"]
        for k in ("cagr", "bench_cagr", "max_dd", "bench_max_dd"):
            if abs(saved[k] - b[k]) > 1e-6:
                bad.append(f"{k}: в JSON {saved[k]:.6f}, сейчас {b[k]:.6f} — "
                           f"данные провайдера изменились, перезапусти run_episode3.py")

    if bad:
        print("\nРАСХОЖДЕНИЯ:")
        for line in bad:
            print("  " + line)
        return 1

    print(f"Сверено с прогоном: CAGR {b['cagr']:.4%}, просадка {b['max_dd']:.4%} — совпадает.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
