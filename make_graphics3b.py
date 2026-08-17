"""
Data Verdict — графика выпуска 3, блоки без анимации данных.

    python make_graphics3b.py
    python make_graphics3b.py --fps 15        # черновой прогон
    python make_graphics3b.py --only 6        # пересобрать один блок

make_graphics3.py закрывает блоки 5, 7, 8, 9. Здесь остальные семь: 1, 2, 3, 4,
6, 10, 11. Разделены не по важности, а по источнику данных — этим блокам нужны
сами ряды (episode3_monthly.csv), а не итоговая статистика.

Почему вообще на каждый блок своя графика. В выпуске 2 картинок было около
тридцати на одиннадцать минут — смена кадра раз в двадцать две секунды при
собственном правиле «не дольше восьми». Здесь на каждый блок идёт видеодорожка
длиной ровно в свою озвучку, и внутри неё всё время что-то меняется.

Нужны: episode3_results.json, episode3_monthly.csv (python export_series3.py),
ffmpeg.
"""
from __future__ import annotations

import json
import pathlib
import sys
import textwrap

import matplotlib.pyplot as plt
import numpy as np

import anim as A
import momentum as m
from make_graphics3 import OUT, audio_seconds, load_monthly, m_run_cached, render_block

RESULTS = pathlib.Path("episode3_results.json")
SOURCE = pathlib.Path("momentum.py")

P = m.MomParams(lookback=12, skip=1, top_n=3, absolute=False)
DEFENSIVE = {"TLT", "IEF", "GLD"}

# Дата для блока 3. Обычный месяц без кризиса: смысл картинки в том, как
# выглядит ранжирование в спокойное время, а не в том, чтобы найти красивый.
RANK_DATE = "2013-12-31"


def card(fig, x, y, w, h, edge):
    fig.add_artist(plt.Rectangle((x, y), w, h, transform=fig.transFigure,
                                 facecolor="#161B22", edgecolor=edge, lw=3))


# --------------------------------------------------------------------------
# Блок 1 — Хук и признание ошибки
# --------------------------------------------------------------------------

def block1(d):
    cards = [("EPISODE 1", "MACD", "DOESN'T WORK", A.RED),
             ("EPISODE 2", "RSI 30/70", "DOESN'T WORK", A.RED),
             ("EPISODE 3", "MOMENTUM 12-1", "?", A.MUTED)]
    lines = ["Two negative verdicts in a row.",
             "Both from the same family: retail chart indicators.",
             "Testing things you expect to fail isn't skepticism.",
             "This one I did not know the answer to."]

    def build(p):
        fig = A.blank()
        A.header(fig, "Two videos. Two verdicts.")
        for i, (ep, name, label, col) in enumerate(cards):
            pi = A.phase(p, 0.04 + i * 0.11, 0.16 + i * 0.11)
            if pi < 0:
                continue
            x = 0.07 + i * 0.30
            card(fig, x, 0.50, 0.26, 0.30, col if pi > 0.6 else A.GRID)
            fig.text(x + 0.02, 0.74, ep, fontsize=22, color=A.MUTED)
            fig.text(x + 0.02, 0.66, name, fontsize=30, color=A.FG)
            if pi > 0.6:
                fig.text(x + 0.02, 0.55, label, fontsize=28 if col == A.RED else 60,
                         color=col)
        pt = A.phase(p, 0.42, 0.95)
        if pt >= 0:
            A.reveal_rows(fig, lines, pt, y0=0.36, dy=0.09, size=30,
                          colors={3: A.TEAL})
        return fig

    return build


# --------------------------------------------------------------------------
# Блок 2 — Правила игры
# --------------------------------------------------------------------------

def block2(d):
    uni = ", ".join(d["universe"])
    rows = [
        f"Universe    {uni}",
        f"Period      {d['period'][0]} to {d['period'][1]}   ({d['main']['months']} months)",
        "Signal      rank by 12-month return, skipping the last month",
        "Hold        top 3, equal weight, rebalanced monthly",
        "Costs       10 bps on turnover (commission + slippage)",
        "Execution   ranked on month-end close, held the whole next month",
        "Benchmark   buy SPY and do nothing",
    ]

    def build(p):
        fig = A.blank()
        A.header(fig, "The rules", "Same protocol as every episode on this channel")
        A.reveal_rows(fig, rows, A.phase(p, 0.02, 0.72), y0=0.76, dy=0.095, size=26)
        if A.phase(p, 0.74, 0.86) >= 0:
            fig.text(0.06, 0.16, "The benchmark turns out to be the whole video.",
                     fontsize=32, color=A.AMBER)
        if A.phase(p, 0.88, 1.0) >= 0:
            fig.text(0.06, 0.08, "Code and notebook: github.com/thedataverdict/backtests",
                     fontsize=24, color=A.MUTED)
        return fig

    return build


# --------------------------------------------------------------------------
# Блок 3 — Что такое моментум
# --------------------------------------------------------------------------

def block3(d):
    mc = load_monthly()
    score = m.momentum_score(mc, P)
    if RANK_DATE not in score.index.strftime("%Y-%m-%d"):
        raise SystemExit(f"нет даты {RANK_DATE} в рядах")
    row = score.loc[score.index.strftime("%Y-%m-%d") == RANK_DATE].iloc[0].dropna()
    row = row.sort_values(ascending=False) * 100
    labels, values = list(row.index), list(row.values)
    top3 = set(labels[:3])

    def build(p):
        fig = A.blank()
        A.header(fig, "Sort by past return. Buy the winners.",
                 f"12-month return, skipping the last month — as of {RANK_DATE}")
        ax = fig.add_axes([0.12, 0.14, 0.80, 0.68])
        ax.axvline(0, color=A.FG, lw=2)
        ax.set_xlabel("12-1 return, %", fontsize=24)
        ax.grid(alpha=.3, axis="x")

        pb = A.phase(p, 0.10, 0.62)
        if pb >= 0:
            cols = [A.TEAL if lb in top3 and pb > 0.85 else A.MUTED for lb in labels]
            A.grow_bars(ax, labels, values, pb, colors=cols, fmt="{:+.1f}%")
            lo, hi = min(values), max(values)
            ax.set_xlim(min(0, lo) * 1.35, max(0, hi) * 1.35)

        if A.phase(p, 0.66, 0.78) >= 0:
            fig.text(0.12, 0.05, "Hold the top three. Equal weight.",
                     fontsize=30, color=A.TEAL)
        if A.phase(p, 0.82, 0.94) >= 0:
            fig.text(0.60, 0.05, "Something is always in the top three.",
                     fontsize=30, color=A.AMBER)
        return fig

    return build


# --------------------------------------------------------------------------
# Блок 4 — Код
# --------------------------------------------------------------------------

def _excerpt(text: str, start: str, end: str) -> list[str]:
    """Кусок исходника между маркерами. Код на экране обязан быть настоящим."""
    i = text.find(start)
    j = text.find(end, i)
    if i < 0 or j < 0:
        # ValueError, а не SystemExit: main() ловит Exception и собирает
        # остальные блоки. SystemExit прошёл бы мимо и унёс весь прогон.
        raise ValueError(f"в {SOURCE} не найден фрагмент {start!r}..{end!r} — "
                         f"движок переписали, поправь маркеры в make_graphics3b.py")
    return text[i:j + len(end)].rstrip().splitlines()


def _clean_code(lines: list[str]) -> list[str]:
    """
    Убирает докстринги и комментарии, выравнивает отступ.

    Исходники движка комментированы по-русски — это правильно для репозитория и
    недопустимо в кадре: канал англоязычный, под аудиторию США. В первой сборке
    блока 4 на экран уехало «Доходность за окно lookback месяцев».

    Сам код при этом остаётся тем же самым, слово в слово. Убираются только
    пояснения, которые в кадре и не нужны — их проговаривает голос, а
    английский подзаголовок стоит в шапке.
    """
    out, in_doc = [], False
    for ln in lines:
        s = ln.strip()
        if in_doc:
            if s.endswith('"""') or s.endswith("'''"):
                in_doc = False
            continue
        if s.startswith('"""') or s.startswith("'''"):
            # однострочный докстринг закрывается на той же строке
            if not (len(s) > 3 and (s.endswith('"""') or s.endswith("'''"))):
                in_doc = True
            continue
        if s.startswith("#"):
            continue
        out.append(ln)

    while out and not out[0].strip():
        out.pop(0)
    while out and not out[-1].strip():
        out.pop()

    pad = min((len(l) - len(l.lstrip()) for l in out if l.strip()), default=0)
    return [l[pad:] if l.strip() else "" for l in out]


def block4(d):
    src = SOURCE.read_text(encoding="utf-8")
    score_src = _clean_code(_excerpt(src, "def momentum_score",
                                     "return end / start - 1.0"))
    weight_src = _clean_code(_excerpt(src, "    # веса на каждый месяц",
                                      "applied = weights.shift(1).fillna(0.0)"))
    for name, block in (("score", score_src), ("weights", weight_src)):
        bad = [l for l in block if any("а" <= ch.lower() <= "я" for ch in l)]
        if bad:
            raise ValueError(f"в кадре блока 4 ({name}) остался русский текст: "
                             f"{bad[0].strip()!r}")
    hot = [i for i, ln in enumerate(weight_src) if "shift(1)" in ln]

    def code_axes(fig):
        ax = fig.add_axes([0.05, 0.04, 0.90, 0.80])
        ax.axis("off")
        return ax

    def show(ax, lines, pp, size, highlight=()):
        """
        Код ставится по центру кадра, а не от верхней кромки.

        Функция score после вычистки докстринга — четыре строки. Прижатые к
        верху, они оставляли под собой пустой экран в половину кадра, и блок
        выглядел недоделанным.
        """
        dy = 0.062 if len(lines) <= 6 else 0.052
        y0 = 0.5 + (len(lines) - 1) * dy / 2
        return A.type_lines(ax, lines, pp, highlight=highlight,
                            y0=y0, dy=dy, size=size)

    def build(p):
        fig = A.blank()
        ax = code_axes(fig)

        pa = A.phase(p, 0.02, 0.34)
        if pa >= 0:
            A.header(fig, "momentum.py — the score",
                     "Price a month ago, over price thirteen months ago.")
            show(ax, score_src, pa, size=30)

        pb = A.phase(p, 0.38, 0.72)
        if pb >= 0:
            fig.clf()
            ax = code_axes(fig)
            A.header(fig, "momentum.py — scores into positions",
                     "Sort, take three, equal weight, everything else zero.")
            show(ax, weight_src, pb, size=25,
                 highlight=set(hot) if pb > 0.9 else ())

        if A.phase(p, 0.76, 1.0) >= 0:
            fig.clf()
            A.header(fig, "weights.shift(1)")
            fig.text(0.06, 0.62,
                     "Weights computed at the end of month t\n"
                     "are applied to the returns of month t+1.",
                     fontsize=40, color=A.FG)
            fig.text(0.06, 0.34,
                     "Delete the shift and you buy things because they went up,\n"
                     "using the fact that they went up, on the days they went up.",
                     fontsize=30, color=A.RED)
            fig.text(0.06, 0.16, "Every video on this channel has a version of this line.",
                     fontsize=26, color=A.MUTED)
        return fig

    return build


# --------------------------------------------------------------------------
# Блок 6 — Где просадка исчезла.  Главный визуал выпуска.
# --------------------------------------------------------------------------

def block6(d):
    res = m_run_cached()

    lo, hi = "2007-06", "2009-06"
    eq = res["equity"].loc[lo:hi]
    bh = res["benchmark"].loc[lo:hi]
    eq, bh = eq / eq.iloc[0], bh / bh.iloc[0]
    w = res["weights"].loc[lo:hi]

    months = list(eq.index)
    holdings = [list(w.loc[dt][w.loc[dt] > 0].index) for dt in months]
    xs = np.arange(len(months))
    labels = [dt.strftime("%b\n%y") if dt.month in (1, 7) else "" for dt in months]

    def build(p):
        fig = A.blank()
        A.header(fig, "Where the drawdown went",
                 "June 2007 – June 2009, $1 invested")

        top = fig.add_axes([0.07, 0.42, 0.88, 0.40])
        pl = A.phase(p, 0.04, 0.62)
        if pl >= 0:
            n = A.draw_line(top, xs, bh.values, pl, color=A.RED, lw=4, label="SPY")
            A.draw_line(top, xs, eq.values, pl, color=A.TEAL, lw=4, label="Momentum 12-1")
            if n >= 2:
                top.text(xs[n - 1], bh.values[n - 1], f"  {bh.values[n-1]:.2f}",
                         color=A.RED, fontsize=26, va="center")
                top.text(xs[n - 1], eq.values[n - 1], f"  {eq.values[n-1]:.2f}",
                         color=A.TEAL, fontsize=26, va="center")
        top.set_xlim(-0.5, len(months) + 2.5)
        top.set_ylim(min(bh.min(), eq.min()) * 0.95, max(bh.max(), eq.max()) * 1.08)
        top.set_xticks([]); top.grid(alpha=.3)
        # легенда только когда линии уже есть — иначе matplotlib ругается
        # на пустой список и кадр уходит с предупреждением в лог
        if pl >= 0:
            top.legend(frameon=False, loc="lower left", fontsize=24)

        bot = fig.add_axes([0.07, 0.12, 0.88, 0.24])
        bot.set_xlim(-0.5, len(months) + 2.5); bot.set_ylim(-0.1, 3.1)
        bot.set_yticks([]); bot.set_xticks(xs); bot.set_xticklabels(labels, fontsize=20)
        for s in bot.spines.values():
            s.set_visible(False)
        shown = int(len(months) * A.ease(min(1.0, max(0.0, A.phase(p, 0.04, 0.62)))))
        for j in range(max(0, shown)):
            for k, tic in enumerate(holdings[j]):
                col = A.TEAL if tic in DEFENSIVE else A.RED
                bot.add_patch(plt.Rectangle((j - 0.42, k + 0.06), 0.84, 0.86,
                                            facecolor=col, alpha=0.85, edgecolor="none"))
                bot.text(j, k + 0.5, tic, ha="center", va="center",
                         fontsize=15, color="#0D1117")
        bot.set_ylabel("held", fontsize=22)

        if A.phase(p, 0.66, 0.76) >= 0:
            fig.text(0.07, 0.04,
                     f"Second half of 2008: {d['defensive_share_late_2008']:.0%} "
                     f"of holdings were treasuries or gold",
                     fontsize=30, color=A.TEAL)
        if A.phase(p, 0.80, 0.90) >= 0:
            fig.text(0.62, 0.04, "Nobody added a crash filter.",
                     fontsize=30, color=A.AMBER)
        return fig

    return build


# --------------------------------------------------------------------------
# Блок 10 — Вердикт
# --------------------------------------------------------------------------

def block10(d):
    s, v = d["main"], d["verdicts"]["vs_spy"]
    c2008 = next(c for c in d["crashes"] if c["window"].startswith("кризис"))
    gives = [f"Worst loss cut roughly in half: "
             f"{s['max_dd']*100:.0f}% against {s['bench_max_dd']*100:.0f}%",
             # с одним знаком: −30,57 округляется до −31, а голос говорит
             # «the index lost thirty» — на экране это выглядело бы ошибкой
             f"In the 2008 crash: {c2008['strategy']*100:.1f}% "
             f"against {c2008['benchmark']*100:.1f}%"]
    costs = [f"{abs(d['delta_pp']):.2f} percentage points a year, forever",
             "12 rebalances a year, taxed unless it's a retirement account",
             "A decade of watching an index fund beat you"]

    def build(p):
        fig = A.blank()
        A.header(fig, "")
        pv = A.phase(p, 0.03, 0.16)
        if pv >= 0:
            fig.text(0.06, 0.80, "THE VERDICT", fontsize=28, color=A.MUTED)
            fig.text(0.06, 0.66, "WORKS, BUT NOT WORTH IT", fontsize=76, color=A.AMBER)
        if A.phase(p, 0.18, 0.26) >= 0:
            fig.text(0.06, 0.59, "for most people", fontsize=30, color=A.MUTED)

        pa = A.phase(p, 0.30, 0.52)
        if pa >= 0:
            fig.text(0.06, 0.48, "WHAT IT DOES", fontsize=26, color=A.TEAL)
            A.reveal_rows(fig, gives, pa, y0=0.41, dy=0.07, size=28)
        pb = A.phase(p, 0.56, 0.84)
        if pb >= 0:
            fig.text(0.06, 0.25, "WHAT IT COSTS", fontsize=26, color=A.RED)
            A.reveal_rows(fig, costs, pb, y0=0.18, dy=0.055, size=26)
        if A.phase(p, 0.88, 1.0) >= 0:
            fig.text(0.52, 0.80, "The data can price the trade.\nIt can't make it for you.",
                     fontsize=34, color=A.FG)
        return fig

    return build


# --------------------------------------------------------------------------
# Блок 11 — Что делать и аутро
# --------------------------------------------------------------------------

def block11(d):
    ew = d["vs_equal_weight"]
    # Строка 27-го кегля от x=0.12 умещает примерно 92 знака. Пункты 2 и 3
    # длиннее, и хвост уходил ЗА правый край кадра: «beat the basket at 6.93%»
    # и «doesn't rewrite old verdicts» зритель не видел все 74 секунды аутро.
    # matplotlib сам не переносит — переносим здесь.
    WRAP = 76
    pts = [("1", "Momentum's edge here was never return. It was drawdown."),
           ("2", "Ask what a backtest was compared against. Same numbers: "
                 f"{d['main']['cagr']*100:.2f}% lost to SPY, beat the basket at "
                 f"{ew['bench_cagr']*100:.2f}%."),
           ("3", "I changed how this channel scores strategies, mid-series, "
                 "and published the check that it doesn't rewrite old verdicts.")]
    pts = [(num, textwrap.fill(txt, WRAP)) for num, txt in pts]
    long = [num for num, txt in pts
            if max(len(s) for s in txt.split("\n")) > WRAP]
    if long:
        raise ValueError(f"блок 11: пункты {long} не влезают в кадр даже после "
                         f"переноса по {WRAP} знакам — резать текст")

    def build(p):
        fig = A.blank()
        A.header(fig, "Three things worth taking out of this")
        pa = A.phase(p, 0.02, 0.55)
        if pa >= 0:
            shown = int(len(pts) * min(1.0, pa) + 0.999)
            for i, (num, txt) in enumerate(pts[:shown]):
                # 0.78, а не 0.74: после переноса пункты стали двухстрочными,
                # и хвост третьего упирался в строку с адресом репозитория.
                y = 0.78 - i * 0.16
                fig.text(0.06, y, num, fontsize=44, color=A.TEAL, va="top")
                fig.text(0.12, y - 0.008, txt, fontsize=27, color=A.FG,
                         va="top", linespacing=1.5)
        if A.phase(p, 0.58, 0.68) >= 0:
            fig.text(0.06, 0.30, "github.com/thedataverdict/backtests",
                     fontsize=32, color=A.MUTED)
        if A.phase(p, 0.72, 0.86) >= 0:
            card(fig, 0.06, 0.10, 0.88, 0.16, A.GRID)
            fig.text(0.08, 0.19, "NEXT WEEK", fontsize=22, color=A.MUTED)
            fig.text(0.08, 0.13, "20 indicators. Same data, same costs, one rule.",
                     fontsize=34, color=A.FG)
        if A.phase(p, 0.90, 1.0) >= 0:
            fig.text(0.62, 0.30, "No signals. No courses.", fontsize=28, color=A.TEAL)
        return fig

    return build


def main() -> int:
    if not RESULTS.exists():
        raise SystemExit(f"нет {RESULTS} — сначала python run_episode3.py")
    d = json.load(open(RESULTS, encoding="utf-8"))

    fps = A.FPS
    if "--fps" in sys.argv:
        fps = int(sys.argv[sys.argv.index("--fps") + 1])
    only = {int(a) for a in sys.argv[sys.argv.index("--only") + 1:]
            if a.isdigit()} if "--only" in sys.argv else None

    plan = [
        (1, block1, 55.0, "01-two-verdicts.mp4"),
        (2, block2, 60.0, "02-rules.mp4"),
        (3, block3, 75.0, "03-what-is-momentum.mp4"),
        (4, block4, 70.0, "04-code.mp4"),
        (6, block6, 90.0, "06-drawdown.mp4"),
        (10, block10, 75.0, "10-verdict.mp4"),
        (11, block11, 70.0, "11-outro.mp4"),
    ]
    if only:
        plan = [p for p in plan if p[0] in only]

    print(f"Рисую блоки выпуска 3 ({fps} кадр/с):")
    total, done, failed = 0.0, [], []
    for block, factory, fallback, name in plan:
        try:
            builder = factory(d)          # данные готовятся до отрисовки кадров
            secs = audio_seconds(block, fallback)
            total += render_block(block, builder, secs, name, fps)
            done.append(name)
        except Exception as e:
            failed.append((block, name, f"{type(e).__name__}: {e}"))
            print(f"  Блок {block:02d}  {name:<24}   ОШИБКА: {type(e).__name__}: {e}")

    print(f"\nСобрано: {len(done)} из {len(plan)}, {total:.0f} с -> {OUT.resolve()}")
    if failed:
        print("\nНе собрались:")
        for block, name, err in failed:
            print(f"  блок {block}: {name} — {err}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
