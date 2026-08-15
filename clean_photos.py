"""
Data Verdict — приведение сгенерированных фотографий к стандарту канала.

    python clean_photos.py

Что делает с каждым файлом:
  1. режет до строгого 16:9 (генерация даёт 1.792, это не то же самое)
  2. выравнивает освещение фона до плоского #F5F3EC

Зачем выравнивание. Nano Banana Pro почти всегда оставляет виньетку, даже когда
в промте четырежды сказано её не делать. Рядом с остальной графикой канала,
которая рисуется кодом на ровной заливке, потемневший угол сразу заметен.

Как считается. Сильно размытая копия кадра — это и есть карта освещения:
предмет мелкий, блюр его размазывает, остаётся только градиент подсветки.
Делим оригинал на эту карту и умножаем на эталонный тон. Виньетка уходит,
фактура бумаги и собственная тень предмета остаются.

Результат кладётся рядом с исходником с суффиксом `-чистый`. Оригиналы
не трогаются: если правка что-то испортит, будет с чем сравнить.
"""
from __future__ import annotations

import pathlib

import numpy as np
from PIL import Image, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
BG = (245, 243, 236)

PATTERNS = [
    "выпуск-0*/5-превью/фоны/*.jpeg",
    "выпуск-0*/4-графики/перебивки/*.jpeg",
    "бренд/*.jpeg",
]


def crop_169(im: Image.Image) -> Image.Image:
    w, h = im.size
    target = h * 16 / 9
    if w > target:
        off = int((w - target) / 2)
        return im.crop((off, 0, w - off, h))
    th = int(w * 9 / 16)
    off = (h - th) // 2
    return im.crop((0, off, w, off + th))


def flatten(im: Image.Image, strength: float = 1.0) -> Image.Image:
    a = np.asarray(im, dtype=np.float32)
    light = np.asarray(im.filter(ImageFilter.GaussianBlur(radius=min(im.size) // 3)),
                       dtype=np.float32)
    light = np.maximum(light, 1.0)
    out = a * (1 - strength) + (a / light * np.array(BG, dtype=np.float32)) * strength
    return Image.fromarray(np.clip(out, 0, 255).astype("uint8"))


def vignette(im: Image.Image) -> float:
    a = np.asarray(im, dtype=np.float32)
    c = [a[25, 25], a[25, -25], a[-25, 25], a[-25, -25]]
    lum = [0.299 * x[0] + 0.587 * x[1] + 0.114 * x[2] for x in c]
    return max(lum) - min(lum)


# Ниже этого порога кадр считается ровным и НЕ правится.
#
# Выравнивание — не бесплатная операция: карта освещения строится размытием,
# и если предмет крупный, блюр «видит» его и оставляет вокруг ореол. На уже
# чистых кадрах это делает хуже, чем было: 01-две-линейки уходили с 2.0 на 7.4,
# 03-жилет с 1.0 на 6.0. Поэтому чиним только то, что действительно сломано.
OK_VIGNETTE = 8.0


def main() -> int:
    files = sorted({p for pat in PATTERNS for p in ROOT.glob(pat)
                    if "-чистый" not in p.stem})
    if not files:
        raise SystemExit("нечего чистить — не найдено ни одного jpeg")

    print(f"{'файл':<30}{'было':>7}{'стало':>7}{'размер':>13}   что сделано")
    print("-" * 78)
    warn = []
    for p in files:
        im = Image.open(p).convert("RGB")
        before = vignette(im)
        cropped = crop_169(im)

        if before <= OK_VIGNETTE:
            out, what = cropped, "только обрезка"
        else:
            out, what = flatten(cropped), "обрезка + выравнивание"
            # Если стало хуже, чем было, — откатываемся. Такое бывает,
            # когда предмет занимает много кадра и портит карту освещения.
            if vignette(out) > before:
                out, what = cropped, "выравнивание откатили, стало хуже"

        after = vignette(out)
        out.save(p.with_name(p.stem + "-чистый.jpg"), quality=95)

        w, h = out.size
        print(f"{p.name:<30}{before:>7.1f}{after:>7.1f}{f'{w}x{h}':>13}   {what}")
        if w < 1920:
            warn.append(f"{p.name}: {w}px по ширине — мало для кадра 1920x1080")
        if after > OK_VIGNETTE:
            warn.append(f"{p.name}: виньетка {after:.1f} осталась выше нормы")

    if warn:
        print("\nВНИМАНИЕ:")
        for w in warn:
            print("  ·", w)
    print(f"\nОбработано: {len(files)}. Оригиналы на месте, рядом файлы `-чистый.jpg`.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
