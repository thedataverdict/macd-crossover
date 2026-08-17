"""
Data Verdict — анимированная графика выпуска 3 (Momentum 12-1).

    python make_graphics3.py

Отличие от выпусков 1 и 2: на выходе не PNG, а MP4 по одному на блок.
Каждый ролик подгоняется под фактическую длину своего файла озвучки.

Почему так. В выпуске 2 на одиннадцать минут пришлось около тридцати картинок —
смена кадра раз в двадцать две секунды. Смотреть это тяжело. Здесь плотность
задаётся частотой кадров, а не количеством PNG: кривая прочерчивается, счётчик
добегает, точки сетки высыпаются по одной. Тон при этом не меняется — никакой
музыки, стоков и восклицаний, всё движение построено на числах из прогона.

Нужны episode3_results.json, ffmpeg. Для блока 6 — ещё и цены (кэш или yfinance).
"""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys
import time

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import anim as A
import momentum as mom
import video

OUT = pathlib.Path("../выпуск-03-momentum/4-графики")
AUDIO = pathlib.Path("../выпуск-03-momentum/2-озвучка-готовая")
RESULTS = pathlib.Path("episode3_results.json")
GRID_CSV = pathlib.Path("episode3_grid.csv")
MONTHLY = pathlib.Path("episode3_monthly.csv")


def load_monthly() -> pd.DataFrame:
    """Месячные закрытия корзины. Единственный источник рядов для графики."""
    if not MONTHLY.exists():
        raise SystemExit(f"нет {MONTHLY} — сначала python export_series3.py")
    return pd.read_csv(MONTHLY, index_col=0, parse_dates=True).dropna()


_RUN = None


def m_run_cached():
    """
    Прогон стратегии на тех же параметрах, что в run_episode3.py.

    Считается один раз на запуск: кадров тысячи, и пересчитывать двадцать лет
    ежемесячной ротации на каждом было бы дороже самой отрисовки.
    """
    global _RUN
    if _RUN is None:
        _RUN = mom.run(load_monthly(),
                       p=mom.MomParams(lookback=12, skip=1, top_n=3),
                       costs=mom.Costs(commission_bps=5.0, slippage_bps=5.0),
                       benchmark="SPY")
    return _RUN


def audio_seconds(block: int, fallback: float) -> float:
    p = AUDIO / f"Блок-{block:02d}.mp3"
    if not p.exists() or shutil.which("ffprobe") is None:
        return fallback
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(p)],
        capture_output=True, text=True).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return fallback


def render_block(block: int, builder, seconds: float, name: str, fps: int = None):
    """
    builder(progress) -> matplotlib Figure. Кадр рисуется и сразу уходит в ffmpeg.

    Прогресс печатается в одну строку. Без него скрипт на трёх тысячах кадров
    выглядит зависшим, и отличить долгий счёт от падения невозможно — ровно это
    и произошло в прошлый раз.
    """
    fps = fps or A.FPS
    n = A.frames_for(seconds, fps)
    OUT.mkdir(parents=True, exist_ok=True)

    stream, t0, step = None, time.time(), max(1, n // 20)
    try:
        for i in range(n):
            raw, size = A.rgb_bytes(builder(i / max(1, n - 1)))
            if stream is None:
                stream = video.Stream(OUT / name, *size, fps=fps)
            stream.write(raw)
            if i % step == 0 or i == n - 1:
                el = time.time() - t0
                eta = el / (i + 1) * (n - i - 1)
                print(f"\r  Блок {block:02d}  {name:<24} "
                      f"{i+1:>5}/{n}  осталось ~{eta/60:.1f} мин   ", end="", flush=True)
        got = stream.close()
    except BaseException:
        if stream is not None:
            stream.__exit__()
        raise
    print(f"\r  Блок {block:02d}  {name:<24} готов: {got:>6.1f} с, "
          f"{n} кадров за {(time.time()-t0)/60:.1f} мин          ")
    return got


# --------------------------------------------------------------------------
# Блок 5 — Результаты против SPY.  Разворот выпуска: сначала проигрыш,
# потом просадка вдвое меньше.
# --------------------------------------------------------------------------

def block5(d):
    """
    Шесть сцен на полторы минуты, в порядке текста: доходность, доллары,
    издержки, старое правило, просадка, вывод.

    Раньше здесь было две сцены на девяносто пять секунд, и сорок из них
    экран не менялся вовсе — ровно та болезнь, из-за которой выпуск 2
    вышел скучным.
    """
    mm = d["main"]
    cagr, bench = mm["cagr"] * 100, mm["bench_cagr"] * 100
    dd, bdd = mm["max_dd"] * 100, mm["bench_max_dd"] * 100
    end_s = 10_000 * (1 + mm["total_return"])
    end_b = 10_000 * (1 + mm["bench_total_return"])

    res = m_run_cached()
    eq, bh = res["equity"], res["benchmark"]
    warm = eq[eq != 1.0].index.min()
    eq, bh = eq.loc[warm:], bh.loc[warm:]
    eq, bh = eq / eq.iloc[0] * 10_000, bh / bh.iloc[0] * 10_000
    xs = np.arange(len(eq))

    def head(fig):
        A.header(fig, "Momentum 12-1 vs SPY",
                 f"{d['period'][0]} – {d['period'][1]}, {mm['months']} months")

    def sc_cagr(fig, pp):
        head(fig)
        fig.text(0.10, 0.62, "MOMENTUM", fontsize=30, color=A.MUTED)
        fig.text(0.10, 0.46, A.count_up(cagr, min(1.0, pp / 0.5), "{:.2f}%"),
                 fontsize=110, color=A.FG)
        if pp > 0.45:
            fig.text(0.52, 0.62, "SPY", fontsize=30, color=A.MUTED)
            fig.text(0.52, 0.46, A.count_up(bench, (pp - 0.45) / 0.4, "{:.2f}%"),
                     fontsize=110, color=A.MUTED)
        if pp > 0.85:
            fig.text(0.10, 0.28, f"It lost by {abs(d['delta_pp']):.2f} points a year.",
                     fontsize=38, color=A.RED)

    def sc_dollars(fig, pp):
        head(fig)
        ax = fig.add_axes([0.08, 0.16, 0.72, 0.62])
        n = A.draw_line(ax, xs, bh.values, pp, color=A.RED, lw=4, label="SPY")
        A.draw_line(ax, xs, eq.values, pp, color=A.TEAL, lw=4, label="Momentum 12-1")
        ax.set_yscale("log"); ax.grid(alpha=.3); ax.set_xticks([])
        ax.set_ylabel("$10,000 invested", fontsize=24)
        ax.legend(frameon=False, loc="upper left", fontsize=24)
        if n >= 2:
            fig.text(0.82, 0.62, f"${bh.values[n-1]:,.0f}", fontsize=44, color=A.RED)
            fig.text(0.82, 0.50, f"${eq.values[n-1]:,.0f}", fontsize=44, color=A.TEAL)
        if pp > 0.9:
            fig.text(0.82, 0.36, f"SPY\n${end_b:,.0f}", fontsize=26, color=A.MUTED)

    def sc_costs(fig, pp):
        head(fig)
        rows = [f"With costs        {cagr:.2f}%",
                f"Trading for free  {d['nocost']['cagr']*100:.2f}%",
                f"Costs explain     {d['cost_drag_pp']:.2f} points",
                f"The gap is        {abs(d['delta_pp']):.2f} points"]
        A.reveal_rows(fig, rows, pp, y0=0.66, dy=0.13, size=44,
                      colors={3: A.RED})
        if pp > 0.9:
            fig.text(0.06, 0.10, "Costs are not the excuse this time.",
                     fontsize=32, color=A.MUTED)

    def sc_oldrule(fig, pp):
        head(fig)
        fig.text(0.06, 0.66, "The rule this channel has used for two videos:",
                 fontsize=30, color=A.MUTED)
        fig.text(0.06, 0.52, "return < benchmark  →  DOESN'T WORK",
                 fontsize=44, color=A.FG)
        if pp > 0.45:
            fig.text(0.06, 0.32, "DOESN'T WORK", fontsize=90, color=A.RED)
        if pp > 0.8:
            fig.text(0.06, 0.16, "I was ready to record it that way.",
                     fontsize=34, color=A.MUTED)

    def sc_drawdown(fig, pp):
        head(fig)
        fig.text(0.06, 0.72, "MAX DRAWDOWN", fontsize=30, color=A.MUTED)
        fig.text(0.10, 0.46, A.count_up(dd, min(1.0, pp / 0.45), "{:.1f}%"),
                 fontsize=130, color=A.TEAL)
        fig.text(0.10, 0.36, "Momentum", fontsize=28, color=A.MUTED)
        if pp > 0.5:
            fig.text(0.55, 0.46, A.count_up(bdd, (pp - 0.5) / 0.4, "{:.1f}%"),
                     fontsize=130, color=A.RED)
            fig.text(0.55, 0.36, "SPY", fontsize=28, color=A.MUTED)

    def sc_verdict(fig, pp):
        head(fig)
        # Один знак после запятой намеренно. Отношение доходностей — 80,6%,
        # и при округлении до целых на экране встало бы «81%», тогда как
        # голос говорит «eighty percent». Расхождение видно только зрителю.
        fig.text(0.06, 0.60, f"{mm['cagr']/mm['bench_cagr']:.1%} of the return",
                 fontsize=76, color=A.FG)
        if pp > 0.3:
            fig.text(0.06, 0.42, f"{abs(mm['max_dd']/mm['bench_max_dd']):.1%} of the pain",
                     fontsize=76, color=A.TEAL)
        if pp > 0.6:
            fig.text(0.06, 0.22,
                     "Not a strategy that failed.\n"
                     "A strategy answering a different question.",
                     fontsize=34, color=A.MUTED)

    spans = [(0.00, 0.24, sc_cagr), (0.24, 0.38, sc_dollars),
             (0.38, 0.50, sc_costs), (0.50, 0.62, sc_oldrule),
             (0.62, 0.82, sc_drawdown), (0.82, 1.01, sc_verdict)]

    def build(p):
        fig = A.blank()
        fn, pp = A.scene(p, spans)
        fn(fig, pp)
        return fig

    return build


# --------------------------------------------------------------------------
# Блок 7 — Сетка параметров. Точки высыпаются, две зелёные остаются.
# --------------------------------------------------------------------------

def block7(d):
    """
    Три сцены: пятилетки, сетка параметров, вывод.

    Раньше весь блок был одной сеткой, а первые сорок секунд текста —
    про четыре пятилетних отрезка. Голос называл одни числа, экран показывал
    другие; на монтаже такое не ловится, потому что картинка сама по себе
    выглядит осмысленной.
    """
    if not GRID_CSV.exists():
        raise SystemExit(f"нет {GRID_CSV} — сначала python run_episode3.py")
    g = pd.read_csv(GRID_CSV)
    deltas = np.sort((g["delta"] * 100).to_numpy())[::-1]
    xs = np.arange(len(deltas))
    beat_all = int((deltas > 0).sum())

    periods = d["by_period"]
    plabels = [r["period"] for r in periods]
    pdeltas = [r["delta"] * 100 for r in periods]

    def sc_periods(fig, pp):
        A.header(fig, "Break it by time",
                 "Four blocks. Momentum minus SPY, percentage points a year.")
        ax = fig.add_axes([0.10, 0.22, 0.84, 0.58])
        ax.axhline(0, color=A.FG, lw=2)
        ax.set_ylabel("pp per year vs SPY", fontsize=24)
        ax.grid(alpha=.3, axis="y")
        A.grow_bars(ax, plabels, pdeltas, min(1.0, pp / 0.6), horizontal=False)
        ax.set_ylim(min(pdeltas) * 1.4, max(pdeltas) * 1.35)
        if pp > 0.62:
            fig.text(0.10, 0.10, "It won one block out of four.",
                     fontsize=36, color=A.FG)
        if pp > 0.80:
            fig.text(0.10, 0.04, "And the one it won is the one with the crash in it.",
                     fontsize=30, color=A.AMBER)

    def sc_grid(fig, pp):
        A.header(fig, f"{len(deltas)} parameter combinations",
                 "lookback 3–12 · with and without the skip month · hold 1–5 funds")
        ax = fig.add_axes([0.08, 0.16, 0.86, 0.64])
        ax.axhline(0, color=A.FG, lw=2)
        ax.set_ylabel("pp per year vs SPY", fontsize=24)
        ax.set_xlabel("combination, best to worst", fontsize=24)
        ax.set_ylim(min(deltas) - 1, max(deltas) + 1)
        ax.set_xlim(-1, len(deltas))
        ax.grid(alpha=.35)
        n = A.fill_points(ax, xs, deltas, min(1.0, pp / 0.55), s=180,
                          colors=[A.TEAL if v > 0 else A.RED for v in deltas])
        beat = int((deltas[:n] > 0).sum()) if n else 0
        fig.text(0.08, 0.06, f"beat SPY: {beat} of {n}", fontsize=34,
                 color=A.TEAL if beat else A.MUTED)
        if pp > 0.60:
            fig.text(0.42, 0.06, f"median {np.median(deltas):+.2f} pp",
                     fontsize=34, color=A.RED)
        if pp > 0.78:
            b = d["grid"]["best"]
            fig.text(0.68, 0.06,
                     f"best: {b['cagr']*100:.2f}%, turnover {b['turnover']:.2f}\n"
                     f"(against {d['main']['avg_turnover']:.2f}) — I don't believe it",
                     fontsize=24, color=A.MUTED)

    def sc_summary(fig, pp):
        A.header(fig, "Three ways to break it")
        rows = [f"Time        won 1 block of 4, {beat_all} of {len(deltas)} parameter sets beat SPY",
                f"Parameters  median combination lost {abs(np.median(deltas)):.2f} pp a year",
                f"Costs       {d['cost_drag_pp']:.2f} pp — real, but not decisive"]
        A.reveal_rows(fig, rows, min(1.0, pp / 0.6), y0=0.66, dy=0.12, size=30)
        if pp > 0.65:
            fig.text(0.06, 0.24, "The return story is weak.", fontsize=44, color=A.RED)
        if pp > 0.85:
            fig.text(0.06, 0.12, "The risk story is the one that holds up.",
                     fontsize=44, color=A.TEAL)

    spans = [(0.00, 0.42, sc_periods), (0.42, 0.86, sc_grid),
             (0.86, 1.01, sc_summary)]

    def build(p):
        fig = A.blank()
        fn, pp = A.scene(p, spans)
        fn(fig, pp)
        return fig

    return build


# --------------------------------------------------------------------------
# Блок 8 — Починка правила. Старое зачёркивается, новое собирается по клеткам.
# --------------------------------------------------------------------------

def block8(d):
    cells = [
        (0.52, 0.55, "WORKS", A.TEAL),
        (0.75, 0.55, "NOT WORTH IT", A.AMBER),
        (0.52, 0.36, "NOT WORTH IT", A.AMBER),
        (0.75, 0.36, "DOESN'T WORK", A.RED),
    ]

    def build(p):
        fig = A.blank()
        A.header(fig, "The verdict rule")

        fig.text(0.08, 0.66, "v1", fontsize=30, color=A.MUTED)
        old = "return < benchmark  →  DOESN'T WORK"
        fig.text(0.08, 0.58, old, fontsize=30,
                 color=A.MUTED if p < 0.25 else "#4A2020")
        if p > 0.25:
            # Зачёркивание прочерчивается, а не появляется целиком
            w = min(1.0, (p - 0.25) / 0.15) * 0.38
            fig.add_artist(plt.Line2D([0.08, 0.08 + w], [0.595, 0.595],
                                      color=A.RED, lw=4, transform=fig.transFigure))

        if p > 0.42:
            pb = (p - 0.42) / 0.5
            fig.text(0.08, 0.44, "v2", fontsize=30, color=A.MUTED)
            fig.text(0.08, 0.36, "two axes:\nreturn, and return\nper unit of drawdown",
                     fontsize=28, color=A.FG)
            fig.text(0.52, 0.66, "risk-adj. better", fontsize=24, color=A.MUTED)
            fig.text(0.75, 0.66, "risk-adj. worse", fontsize=24, color=A.MUTED)
            fig.text(0.40, 0.55, "return better", fontsize=24, color=A.MUTED)
            fig.text(0.40, 0.36, "return worse", fontsize=24, color=A.MUTED)
            shown = int(len(cells) * min(1.0, pb) + 0.999)
            for x, y, txt, col in cells[:shown]:
                fig.text(x, y, txt, fontsize=30, color=col)
        return fig

    return build


# --------------------------------------------------------------------------
# Блок 9 — Вопрос бенчмарка. Три вопроса, три ответа.
# --------------------------------------------------------------------------

def block9(d):
    ew = d["vs_equal_weight"]
    ew_cagr = (ew["equal_weight"] if "equal_weight" in ew else ew["bench_cagr"]) * 100
    rows = [
        ("Will this beat the S&P?", "NO", A.RED),
        ("Better deal per unit of risk?", "YES", A.TEAL),
        ("Better than the same ten funds equally?", "YES", A.TEAL),
    ]

    def build(p):
        fig = A.blank()
        A.header(fig, "Three questions. Same numbers.")
        shown = int(len(rows) * min(1.0, p / 0.8) + 0.999)
        for i, (q, a, col) in enumerate(rows[:shown]):
            y = 0.66 - i * 0.16
            fig.text(0.08, y, q, fontsize=32, color=A.FG)
            fig.text(0.78, y, a, fontsize=40, color=col)
        if p > 0.85:
            fig.text(0.08, 0.12,
                     f"momentum {d['main']['cagr']*100:.2f}%   ·   "
                     f"equal weight {ew_cagr:.2f}%",
                     fontsize=30, color=A.MUTED)
        return fig

    return build


def main() -> int:
    if shutil.which("ffmpeg") is None:
        raise SystemExit("нужен ffmpeg")
    if not RESULTS.exists():
        raise SystemExit(f"нет {RESULTS} — сначала python run_episode3.py")
    d = json.load(open(RESULTS, encoding="utf-8"))

    # --fps 15 — черновой прогон вдвое быстрее. Движение здесь не съёмка,
    # а числа и текст, на 15 кадрах разница почти не читается; для финальной
    # версии всё же 30.
    fps = A.FPS
    if "--fps" in sys.argv:
        fps = int(sys.argv[sys.argv.index("--fps") + 1])
    # --only 7 8 — пересобрать конкретные блоки, не трогая готовые
    only = {int(a) for a in sys.argv[sys.argv.index("--only") + 1:]
            if a.isdigit()} if "--only" in sys.argv else None

    print(f"Рисую анимированные блоки выпуска 3 ({fps} кадр/с):")
    plan = [
        (5, block5(d), 95.0, "05-results.mp4"),
        (7, block7(d), 105.0, "07-grid.mp4"),
        (8, block8(d), 130.0, "08-rule.mp4"),
        (9, block9(d), 85.0, "09-benchmark.mp4"),
    ]
    if only:
        plan = [p for p in plan if p[0] in only]
    # Каждый блок собирается отдельно. Падение одного не должно уносить
    # остальные: в прошлый раз ошибка в блоке 7 оставила от всей графики
    # один-единственный файл, и причина была не видна.
    total, done, failed = 0.0, [], []
    for block, builder, fallback, name in plan:
        secs = audio_seconds(block, fallback)
        try:
            total += render_block(block, builder, secs, name, fps)
            done.append(name)
        except Exception as e:
            failed.append((block, name, f"{type(e).__name__}: {e}"))
            print(f"  Блок {block:02d}  {name:<28}   ОШИБКА: {type(e).__name__}: {e}")

    print(f"\nСобрано: {len(done)} из {len(plan)}, {total:.0f} с -> {OUT.resolve()}")
    if failed:
        print("\nНе собрались:")
        for block, name, err in failed:
            print(f"  блок {block}: {name} — {err}")
        return 1
    print("Остальные семь блоков — python make_graphics3b.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
