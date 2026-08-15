"""
Data Verdict — правило вердикта. Одно на весь канал.

ИСТОРИЯ ИЗМЕНЕНИЙ
-----------------
v1 (выпуски 1-2): вердикт по одной цифре — CAGR против бенчмарка.
    Ниже бенчмарка → DOESN'T WORK. Точка.

v2 (с выпуска 3): две оси — абсолютная доходность И доходность на единицу риска.

    Почему пришлось менять. На кросс-секционном моментуме v1 выдало
    DOESN'T WORK для стратегии, которая даёт 80% доходности бенчмарка
    при 47% его просадки. Это не «не работает» — это другая точка на
    кривой риск-доходность, и большинство разумных людей выберут её.
    Правило, которое этого не видит, сломано.

    Проверка на честность: обе версии правила дают ОДИНАКОВЫЙ вердикт
    для выпусков 1 и 2. Правило переписано не для того, чтобы задним
    числом переиграть прошлые результаты. См. recheck_v1_verdicts.py.

MIT licence.
"""
from __future__ import annotations

from dataclasses import dataclass

WORKS = "WORKS"
NOT_WORTH_IT = "WORKS BUT NOT WORTH IT"
DOESNT_WORK = "DOESN'T WORK"

# Пороги значимости. Меньше — считаем, что разницы нет.
CAGR_MARGIN = 0.005      # 0,5 процентного пункта годовых
ROMAD_MARGIN = 0.10      # 10% относительной разницы


@dataclass
class Verdict:
    label: str
    cagr_edge: float          # п.п. годовых против бенчмарка
    romad: float              # доходность на единицу просадки
    bench_romad: float
    romad_edge: float         # относительная разница, доля
    reason: str

    def __str__(self) -> str:
        return f"{self.label}  ({self.reason})"


def romad(cagr: float, max_dd: float) -> float:
    """
    Return over Maximum Drawdown. Сколько годовых процентов приносит
    единица худшей просадки.

    Грубая метрика, но у неё есть свойство, которого нет у Шарпа:
    её понимает человек, который не открывал учебник. «Я заработал
    столько-то, и вот сколько мне за это пришлось пережить.»

    Шарп считаем рядом и проверяем, что он не спорит.
    """
    if max_dd == 0:
        return float("inf") if cagr > 0 else float("nan")
    return cagr / abs(max_dd)


def decide(cagr: float, bench_cagr: float,
           max_dd: float, bench_max_dd: float) -> Verdict:
    """
    Две оси. Стратегия должна выиграть хотя бы по одной, чтобы
    не получить DOESN'T WORK, и по обеим — чтобы получить WORKS.

                          риск-скорр. лучше   риск-скорр. хуже
    доходность лучше            WORKS          NOT WORTH IT
    доходность хуже         NOT WORTH IT       DOESN'T WORK

    Смысл диагонали: если стратегия выигрывает по одной оси и
    проигрывает по другой — это сделка, а не победа. Она что-то
    даёт и что-то берёт, и стоит ли она того, зависит от того,
    кто ты. Наша задача — назвать цену, а не решать за зрителя.
    """
    r, br = romad(cagr, max_dd), romad(bench_cagr, bench_max_dd)
    cagr_edge = cagr - bench_cagr
    romad_edge = (r - br) / abs(br) if br not in (0, float("inf")) else float("nan")

    ret_better = cagr_edge > CAGR_MARGIN
    ret_worse = cagr_edge < -CAGR_MARGIN
    risk_better = romad_edge > ROMAD_MARGIN
    risk_worse = romad_edge < -ROMAD_MARGIN

    if ret_better and risk_better:
        label = WORKS
        reason = (f"beats the benchmark on return by {cagr_edge*100:.2f}pp "
                  f"and on return-per-drawdown by {romad_edge*100:.0f}%")
    elif ret_worse and risk_worse:
        label = DOESNT_WORK
        reason = (f"loses {abs(cagr_edge)*100:.2f}pp of return and "
                  f"{abs(romad_edge)*100:.0f}% of return-per-drawdown")
    elif ret_worse and risk_better:
        label = NOT_WORTH_IT
        reason = (f"cuts drawdown enough to win on risk-adjusted terms "
                  f"({r:.2f} vs {br:.2f}), but gives up "
                  f"{abs(cagr_edge)*100:.2f}pp of return a year")
    elif ret_better and risk_worse:
        label = NOT_WORTH_IT
        reason = (f"earns {cagr_edge*100:.2f}pp more a year, but pays for it "
                  f"with a worse drawdown ({r:.2f} vs {br:.2f} per unit of pain)")
    else:
        # где-то в пределах порога — значимого преимущества нет
        label = DOESNT_WORK
        reason = (f"no meaningful edge either way "
                  f"({cagr_edge*100:+.2f}pp return, {romad_edge*100:+.0f}% risk-adjusted)")

    return Verdict(label, cagr_edge, r, br, romad_edge, reason)


def explain(v: Verdict, name: str = "") -> str:
    head = f"  VERDICT{(' — ' + name) if name else ''}"
    return "\n".join([
        head,
        f"    {v.label}",
        f"    return edge          {v.cagr_edge*100:>+8.2f} pp/yr",
        f"    return per drawdown  {v.romad:>8.2f}   benchmark {v.bench_romad:>6.2f}"
        f"   ({v.romad_edge*100:+.0f}%)",
        f"    {v.reason}",
    ])
