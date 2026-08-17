"""
Data Verdict — анимационный слой поверх графики.

Зачем он появился. В выпуске 2 на одиннадцать минут пришлось около тридцати
картинок — одна смена кадра каждые двадцать две секунды. В блоке про решающую
сделку две картинки на полторы минуты, в блоке «Вердикт» одна на пятьдесят
секунд. В монтажном листе при этом написано «ни один кадр не висит дольше
восьми секунд». Правило нарушалось втрое.

Тон менять не нужно: спокойная подача без хайпа — это и есть канал. Провалена
была плотность картинки, а не интонация. Здесь собраны приёмы, которые дают
движение, не добавляя ни музыки, ни стоковых кадров, ни восклицаний:

  draw_line   — кривая прочерчивается слева направо
  count_up    — число набегает до значения
  fill_points — точки высыпаются на график по одной
  reveal_rows — строки таблицы появляются сверху вниз

Всё движение построено на реальных данных: линия рисуется по фактическому ряду,
счётчик добегает до цифры из прогона, точки — это настоящие комбинации сетки.
Ничего декоративного, что не соответствовало бы числу.

Кадры отдаются в video.render, который собирает их в MP4 с точной длительностью.

MIT licence.
"""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

BG, GRID = "#0D1117", "#21262D"
FG, MUTED = "#E6EDF3", "#8B949E"
TEAL, RED, AMBER = "#2DD4A7", "#E24B4A", "#EF9F27"

FIG = (19.2, 10.8)
FPS = 30


def pick_font() -> str:
    """
    Первый доступный шрифт из списка предпочтений.

    Раньше здесь было жёстко прописано «Lato» — он стоял на машине, где
    писался код, но не на Windows. Matplotlib в таком случае не падает,
    а сыплет предупреждениями findfont и молча подставляет свой шрифт.
    Хуже всего, что графика при этом собирается — просто другой гарнитурой,
    и расходится с превью.

    Lato стоит поставить: он бесплатный, и тогда всё оформление канала
    будет одним шрифтом на любой машине. fonts.google.com/specimen/Lato
    """
    have = {f.name for f in font_manager.fontManager.ttflist}
    for name in ("Lato", "Segoe UI", "Arial", "Helvetica",
                 "Liberation Sans", "DejaVu Sans"):
        if name in have:
            return name
    return "sans-serif"


FONT = pick_font()
if FONT != "Lato":
    print(f"  [шрифт] Lato не найден, беру {FONT}. "
          f"Для единого вида с превью поставь Lato: fonts.google.com/specimen/Lato")

# Предупреждения findfont только шумят — решение уже принято выше
import logging  # noqa: E402
logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)

plt.rcParams.update({
    "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG,
    "axes.edgecolor": GRID, "text.color": FG, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "grid.color": GRID,
    "font.size": 22, "font.family": FONT,
    # 19.2 x 10.8 дюйма при 100 dpi = ровно 1920x1080. dpi задаётся явно:
    # rgb_bytes берёт размер холста как есть, и чужой matplotlibrc с dpi 72
    # молча дал бы кадр 1382x778.
    "figure.dpi": 100, "savefig.dpi": 100,
    "axes.spines.top": False, "axes.spines.right": False,
})


def ease(t: float) -> float:
    """Плавный старт и остановка. Линейное движение выглядит механическим."""
    return t * t * (3 - 2 * t)


def frames_for(seconds: float, fps: int = FPS) -> int:
    return max(1, int(round(seconds * fps)))


def save(fig, path):
    fig.savefig(path, dpi=100)
    plt.close(fig)
    return path


def rgb_bytes(fig):
    """
    Кадр как сырые RGB-байты, без промежуточного PNG.

    Раньше каждый кадр сохранялся на диск и тут же читался обратно. На четыре
    блока выпуска 3 приходится больше двенадцати тысяч кадров 1920x1080 —
    это гигабайты временных файлов и сжатие PNG на каждом кадре, притом что
    ffmpeg всё равно ждёт несжатый поток.

    Возвращает (байты, (ширина, высота)).
    """
    import numpy as np
    fig.canvas.draw()
    w, h = fig.canvas.get_width_height()
    arr = np.asarray(fig.canvas.buffer_rgba())[:, :, :3]
    plt.close(fig)
    return np.ascontiguousarray(arr).tobytes(), (w, h)


# --------------------------------------------------------------------------
# Приёмы
# --------------------------------------------------------------------------

def phase(p: float, start: float, end: float) -> float:
    """
    Локальный прогресс внутри отрезка сценария.

    Возвращает -1, пока отрезок не начался, дальше 0..1, после конца — 1.
    Блоки длинные (до двух с половиной минут) и состоят из нескольких сцен;
    без этой функции в каждом блоке заново пишется одна и та же арифметика
    с min/max, и одна опечатка в делителе даёт сцену, которая не доигрывает.

        pa = phase(p, 0.00, 0.30)   # первая сцена
        pb = phase(p, 0.30, 0.55)   # вторая
        if pb >= 0: ...
    """
    if p < start:
        return -1.0
    if p >= end or end <= start:
        return 1.0
    return (p - start) / (end - start)


def scene(p: float, spans):
    """
    Выбирает активную сцену блока и её локальный прогресс.

        spans = [(0.00, 0.24, draw_cagr), (0.24, 0.40, draw_dollars), ...]
        fn, pp = scene(p, spans)
        fn(fig, pp)

    Блоки длинные, и голос за две минуты успевает сказать пять разных вещей.
    Рисовать их поверх друг друга нельзя — экран превращается в свалку; гасить
    через fig.clf() можно, но тогда каждая сцена обязана помнить, что было до
    неё. Здесь на кадр рисуется ровно одна сцена, та, которой сейчас место.

    spans должны идти по возрастанию и покрывать 0..1 без дыр.
    """
    for start, end, fn in spans:
        if start <= p < end:
            return fn, ((p - start) / (end - start) if end > start else 1.0)
    return spans[-1][2], 1.0


def draw_line(ax, x, y, progress: float, **kw):
    """
    Кривая, прочерченная на долю progress своей длины.

    Главный приём выпуска. Готовая кривая, появившаяся мгновенно, — это
    иллюстрация; кривая, которая рисуется, пока голос называет цифры, —
    это событие, от которого не отводят глаз.
    """
    n = max(2, int(len(x) * ease(min(1.0, max(0.0, progress)))))
    ax.plot(x[:n], y[:n], **kw)
    return n


def count_up(value: float, progress: float, fmt: str = "{:.0f}") -> str:
    """Число, добегающее до значения. Работает и для отрицательных."""
    return fmt.format(value * ease(min(1.0, max(0.0, progress))))


def fill_points(ax, xs, ys, progress: float, colors=None, **kw):
    """
    Точки высыпаются по одной.

    Написан для сетки параметров: «тридцать две комбинации, обыграли две».
    Пока точки сыплются, зритель считает вместе с диктором, и финальная
    остановка читается как результат, а не как подпись.

    colors — список цветов на КАЖДУЮ точку, режется здесь же по progress.
    Раньше он передавался снаружи через color=, а scatter принимает список
    только через c=, и весь блок падал на первом же кадре.
    """
    n = int(len(xs) * ease(min(1.0, max(0.0, progress))))
    if n:
        if colors is not None:
            ax.scatter(xs[:n], ys[:n], c=list(colors)[:n], **kw)
        else:
            ax.scatter(xs[:n], ys[:n], **kw)
    return n


def reveal_rows(fig, rows, progress: float, x=0.08, y0=0.72, dy=0.11,
                size=34, colors=None):
    """Строки появляются сверху вниз — под перечисление голосом."""
    shown = int(len(rows) * min(1.0, max(0.0, progress)) + 0.999)
    for i, text in enumerate(rows[:shown]):
        c = (colors or {}).get(i, FG)
        fig.text(x, y0 - i * dy, text, fontsize=size, color=c)
    return shown


def grow_bars(ax, labels, values, progress: float, colors=None, horizontal=True,
              fmt="{:+.2f}"):
    """
    Полосы вырастают из нуля. Подпись появляется, когда полоса доросла.

    Подпись намеренно привязана к длине полосы, а не к общему прогрессу:
    число, стоящее на пустом месте до того, как полоса до него дотянулась,
    читается как ошибка отрисовки.
    """
    k = ease(min(1.0, max(0.0, progress)))
    cols = colors or [TEAL if v > 0 else RED for v in values]
    pos = range(len(values))
    if horizontal:
        ax.barh(list(pos), [v * k for v in values], color=cols, height=0.62)
        ax.set_yticks(list(pos)); ax.set_yticklabels(labels)
        ax.invert_yaxis()
    else:
        ax.bar(list(pos), [v * k for v in values], color=cols, width=0.62)
        ax.set_xticks(list(pos)); ax.set_xticklabels(labels)
    if k > 0.9:
        for i, v in zip(pos, values):
            if horizontal:
                ax.text(v * k, i, "  " + fmt.format(v), va="center",
                        ha="left" if v >= 0 else "right", fontsize=22, color=FG)
            else:
                ax.text(i, v * k, fmt.format(v), ha="center",
                        va="bottom" if v >= 0 else "top", fontsize=22, color=FG)
    return k


def type_lines(ax, lines, progress: float, highlight=(), x=0.02, y0=0.96,
               dy=0.052, size=25):
    """
    Код проявляется строка за строкой, отмеченные строки подсвечиваются.

    highlight — номера строк (с нуля), которые должны загореться, когда до них
    дойдёт очередь. Для выпуска 3 это weights.shift(1): вся мысль блока 4
    держится на одной строке, и она должна отличаться от остальных не голосом
    диктора, а картинкой.
    """
    shown = int(len(lines) * ease(min(1.0, max(0.0, progress))) + 0.999)
    for i, line in enumerate(lines[:shown]):
        hot = i in highlight
        ax.text(x, y0 - i * dy, line or " ", transform=ax.transAxes,
                fontsize=size, family="monospace", va="top",
                color=TEAL if hot else FG,
                bbox=dict(facecolor="#12301F", edgecolor="none", pad=4) if hot else None)
    return shown


def header(fig, text, sub=None):
    fig.text(0.06, 0.94, text, fontsize=34, color=FG)
    if sub:
        fig.text(0.06, 0.89, sub, fontsize=24, color=MUTED)
    fig.text(0.955, 0.955, "DATA VERDICT", fontsize=20, color=MUTED, ha="right")


def blank():
    fig = plt.figure(figsize=FIG)
    return fig
