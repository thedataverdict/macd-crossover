"""
Data Verdict — заставка канала. 1920x1080, 2.4 секунды.

    python make_intro.py

ВАЖНО, ГДЕ ЕЁ СТАВИТЬ. Не в самое начало ролика, а СРАЗУ ПОСЛЕ ХУКА, на стыке
с блоком «Test rules». Первые секунды решают удержание, и там должна быть
цифра, а не логотип: «89% win rate», «Zero of 123». Опенер перед хуком съедает
ровно тот момент, ради которого зритель остаётся. Ни у Smart Risk, ни у
Trading Rush опенеров в начале нет.

Что происходит на экране: три вердикта штампуются один за другим, потом
остаётся название и строчка позиционирования. Никакой музыки и анимации ради
анимации — та же логика, что во всей графике канала.

Рендерится кодом, как и остальная графика. Нужен ffmpeg.
"""
from __future__ import annotations

import pathlib
import shutil
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1920, 1080, 30
OUT = pathlib.Path("../бренд/DataVerdict-intro.mp4")
STILL = pathlib.Path("../бренд/DataVerdict-intro-кадр.png")

BG = (13, 17, 23)
FG = (230, 237, 243)
MUTED = (139, 148, 158)
TEAL = (45, 212, 167)
RED = (226, 75, 74)
AMBER = (239, 159, 39)

BLACK_F = "/usr/share/fonts/truetype/lato/Lato-Black.ttf"
BOLD_F = "/usr/share/fonts/truetype/lato/Lato-Bold.ttf"
REG_F = "/usr/share/fonts/truetype/lato/Lato-Regular.ttf"

# (длительность в секундах, что показать)
#   verdict:N — штамп N-го вердикта
#   wordmark  — название и строчка позиционирования
TIMELINE = [
    (0.18, "blank"),
    (0.42, "verdict:0"),
    (0.42, "verdict:1"),
    (0.42, "verdict:2"),
    (0.96, "wordmark"),
]

VERDICTS = [
    ("WORKS", TEAL),
    ("DOESN'T WORK", RED),
    ("WORKS BUT NOT WORTH IT", AMBER),
]

TAGLINE = "They teach it. We test it."


def fit(d, text, font_path, target_w, hi=300):
    lo = 10
    while lo < hi - 1:
        mid = (lo + hi) // 2
        if d.textbbox((0, 0), text, font=ImageFont.truetype(font_path, mid))[2] <= target_w:
            lo = mid
        else:
            hi = mid
    return ImageFont.truetype(font_path, lo)


def ctr(d, text, font, cy, color):
    b = d.textbbox((0, 0), text, font=font)
    d.text(((W - b[2]) / 2 - b[0], cy - (b[3] - b[1]) / 2 - b[1]), text, font=font, fill=color)


def frame(stage: str, t: float) -> Image.Image:
    """t — прогресс внутри стадии, 0..1."""
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)

    if stage == "blank":
        return im

    if stage.startswith("verdict:"):
        i = int(stage.split(":")[1])
        text, color = VERDICTS[i]
        f = fit(d, text, BLACK_F, int(W * 0.72))
        ctr(d, text, f, H / 2, color)

        # Тонкая черта под вердиктом прочерчивается за первую треть стадии.
        grow = min(1.0, t * 3)
        b = d.textbbox((0, 0), text, font=f)
        half = b[2] / 2 * grow
        y = H / 2 + (b[3] - b[1]) / 2 + 26
        d.rectangle([W / 2 - half, y, W / 2 + half, y + 5], fill=color)

        # Предыдущие вердикты остаются мелко в правом нижнем углу —
        # чтобы к концу заставки все три были видны разом.
        fs = ImageFont.truetype(BOLD_F, 26)
        for k in range(i):
            prev, pc = VERDICTS[k]
            d.text((W - 520, H - 150 + k * 38), prev, font=fs, fill=pc)
        return im

    # wordmark
    f = fit(d, "DATA VERDICT", BLACK_F, int(W * 0.52))
    ctr(d, "DATA VERDICT", f, H / 2 - 40, FG)

    b = d.textbbox((0, 0), "DATA VERDICT", font=f)
    y = H / 2 - 40 + (b[3] - b[1]) / 2 + 34
    half = b[2] / 2 * min(1.0, t * 2.5)
    d.rectangle([W / 2 - half, y, W / 2 + half, y + 4], fill=TEAL)

    if t > 0.35:
        ft = ImageFont.truetype(REG_F, 42)
        ctr(d, TAGLINE, ft, H / 2 + 92, MUTED)
    return im


def main() -> int:
    if shutil.which("ffmpeg") is None:
        raise SystemExit("нужен ffmpeg")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="dv_intro_"))
    n = 0
    for secs, stage in TIMELINE:
        total = max(1, int(secs * FPS))
        for k in range(total):
            frame(stage, k / total).save(tmp / f"{n:05d}.png")
            n += 1

    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-framerate", str(FPS), "-i", str(tmp / "%05d.png"),
                    "-c:v", "libx264", "-preset", "slow", "-crf", "18",
                    "-pix_fmt", "yuv420p", str(OUT)], check=True)

    frame("wordmark", 1.0).save(STILL)
    shutil.rmtree(tmp, ignore_errors=True)

    dur = sum(s for s, _ in TIMELINE)
    print(f"Кадров: {n}   длительность: {dur:.2f} с")
    print("Готово ->", OUT.resolve())
    print("Стоп-кадр ->", STILL.resolve())
    print("\nСтавить ПОСЛЕ хука, на стыке с блоком «Test rules». Не в начало ролика.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
