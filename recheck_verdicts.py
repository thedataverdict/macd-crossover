"""
Data Verdict — проверка нового правила вердикта на старых выпусках.

    python recheck_verdicts.py

Зачем это существует. В выпуске 3 правило вердикта пришлось переписать:
старая версия судила по одной цифре (CAGR) и выдавала DOESN'T WORK
стратегии, которая даёт 80% доходности бенчмарка при 47% его просадки.

Менять правило после того, как увидел результат, — классический способ
подогнать вывод под то, что хочется. Поэтому правило прогоняется по всем
прошлым выпускам, и результат публикуется независимо от того, какой он.

Если бы v2 переписало вердикты первых двух выпусков — это был бы повод
не менять правило, а признать, что первые два выпуска судили неверно.
Скрипт печатает и то, и другое.

MIT licence.
"""
from __future__ import annotations

import json
import os

import verdict as V

HERE = os.path.dirname(os.path.abspath(__file__))

# published=True — выпуск уже вышел, вердикт озвучен публично.
# Именно по ним проверяется, не переписывает ли новое правило историю.
# Выпуск 3 — тот, из-за которого правило и меняется, он не в счёт.
EPISODES = [
    ("episode1_results.json", "Выпуск 1 — MACD 12/26/9", "main", True),
    ("episode2_results.json", "Выпуск 2 — RSI 14, 30/70", "main", True),
    ("episode3_results.json", "Выпуск 3 — Momentum 12-1 против SPY", "main", False),
]


def verdict_v1(cagr, bench_cagr, max_dd, bench_max_dd) -> str:
    """Правило, по которому судились выпуски 1 и 2. Сохранено дословно."""
    if cagr <= bench_cagr:
        return V.DOESNT_WORK
    if max_dd < bench_max_dd:
        return V.NOT_WORTH_IT
    return V.WORKS


def main() -> int:
    print("=" * 78)
    print("  ПЕРЕСМОТР ВЕРДИКТОВ — правило v1 против правила v2")
    print("=" * 78)
    print(f"  Пороги v2: доходность {V.CAGR_MARGIN*100:.1f} п.п., "
          f"риск-скорр. {V.ROMAD_MARGIN*100:.0f}%\n")

    changed = []

    for fname, label, key, published in EPISODES:
        path = os.path.join(HERE, fname)
        if not os.path.exists(path):
            print(f"  [пропуск] {label}: нет {fname}")
            continue

        s = json.load(open(path, encoding="utf-8"))[key]
        args = (s["cagr"], s["bench_cagr"], s["max_dd"], s["bench_max_dd"])
        old, new = verdict_v1(*args), V.decide(*args)
        differs = old != new.label
        if differs and published:
            changed.append(label)

        flag = ("  ← ИЗМЕНИЛСЯ" if published else "  ← из-за него правило и меняется") \
            if differs else ""
        print(f"  {label}{flag}")
        print(f"    CAGR                {s['cagr']:>8.2%}   бенчмарк {s['bench_cagr']:>8.2%}")
        print(f"    Просадка            {s['max_dd']:>8.2%}   бенчмарк {s['bench_max_dd']:>8.2%}")
        print(f"    Доход / просадка    {new.romad:>8.2f}   бенчмарк {new.bench_romad:>8.2f}"
              f"   ({new.romad_edge*100:+.0f}%)")
        print(f"    v1  {old}")
        print(f"    v2  {new.label}")
        print(f"        {new.reason}\n")

    print("-" * 78)
    if not changed:
        print("  Ни один УЖЕ ОПУБЛИКОВАННЫЙ вердикт не изменился.")
        print("  Новое правило видит то, чего не видело старое, но не переигрывает")
        print("  задним числом уже сказанное вслух. Менять правило можно.")
    else:
        print("  ВНИМАНИЕ: изменились опубликованные вердикты — " + ", ".join(changed))
        print("  Это не повод тихо подменить правило. Об этом надо сказать вслух")
        print("  в ролике и выпустить исправление по каждому затронутому выпуску.")
    print("=" * 78)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
