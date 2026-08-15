"""
Data Verdict — варианты хук-кадра выпуска 2 (01-hook.png).

    python make_hook_variants.py

Зачем отдельный скрипт. В текущем 01-hook.png красная подпись налезает на цифры:
card() расставляет строки по накопленной сумме кегля, а при перепаде 260 -> 50
этот расчёт разъезжается. Здесь позиции считаются от реальных боксов текста,
а не от суммы размеров, поэтому наложения нет по построению.

Делает по одному PNG на каждый шрифт — выбрать глазами, потом перенести
победивший в make_graphics2.py.

Ничего не скачивает: перебираются только шрифты, уже установленные в системе.
"""
from __future__ import annotations

import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

OUT = pathlib.Path("../выпуск-02-rsi/4-графики/варианты-хука")
BG, FG, RED = "#0D1117", "#E6EDF3", "#E24B4A"
FIG = (19.2, 10.8)

BIG = "89%"
SUB = "win rate   ·   and it still loses"

# (имя файла, семейство, вес, разрядка большой строки)
VARIANTS = [
    ("01-dejavu-bold",      "DejaVu Sans",           "bold",   0.0),
    ("02-lato-black",       "Lato",                  "black",  0.0),
    ("03-lato-black-wide",  "Lato",                  "black",  0.06),
    ("04-narrow-bold",      "Liberation Sans Narrow", "bold",  0.0),
    ("05-nimbus-bold",      "Nimbus Sans",           "bold",   0.0),
    ("06-nimbus-narrow",    "Nimbus Sans Narrow",    "bold",   0.02),
]


def hook(fname: str, family: str, weight: str, spacing: float) -> None:
    fig = plt.figure(figsize=FIG, facecolor=BG)

    # Большая строка. Разрядка делается вручную: matplotlib не умеет letter-spacing,
    # а на крупном кегле плотные цифры выглядят тяжело.
    big = BIG if spacing == 0 else (" " * max(1, int(spacing * 40))).join(BIG)
    t = fig.text(0.5, 0.545, big, ha="center", va="center",
                 fontsize=300, color=FG, family=family, weight=weight)

    # Подпись ставим ПОД реальным нижним краем цифр, а не по сумме кеглей.
    # Именно эта разница и чинит наложение в исходном кадре.
    fig.canvas.draw()
    bb = t.get_window_extent(fig.canvas.get_renderer())
    y_sub = bb.y0 / fig.bbox.height - 0.075

    fig.text(0.5, y_sub, SUB, ha="center", va="top",
             fontsize=52, color=RED, family=family, weight="normal")

    fig.text(0.5, 0.055, "DATA VERDICT", ha="center", va="center",
             fontsize=22, color="#8B949E", family=family, alpha=.7)

    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{fname}.png", dpi=100, facecolor=BG)
    plt.close(fig)


def main() -> int:
    have = {f.name for f in fm.fontManager.ttflist}
    made, skipped = [], []
    for fname, family, weight, spacing in VARIANTS:
        if family not in have:
            skipped.append(f"{fname} ({family} не установлен)")
            continue
        hook(fname, family, weight, spacing)
        made.append(fname)
        print(f"  {fname:<20} {family} {weight}")

    if skipped:
        print("\nПропущено:")
        for s in skipped:
            print("  ", s)

    # Контрольный лист — все варианты подряд, чтобы сравнивать не по одному
    from PIL import Image
    if made:
        ims = [Image.open(OUT / f"{m}.png").resize((640, 360)) for m in made]
        cols, rows = 2, (len(ims) + 1) // 2
        sheet = Image.new("RGB", (cols * 640, rows * 360), (13, 17, 23))
        for i, im in enumerate(ims):
            sheet.paste(im, ((i % cols) * 640, (i // cols) * 360))
        sheet.save(OUT / "_все-варианты.png")
        print(f"\nСравнение: {OUT / '_все-варианты.png'}")

    print(f"\nГотово: {len(made)} вариантов в {OUT.resolve()}")
    print("Победивший перенести в make_graphics2.py -> card() для 01-hook.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
