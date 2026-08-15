"""
Data Verdict — «запись экрана» с кодом для ВЫПУСКА 2 (RSI).

    python make_screen_code2.py

Отличается от make_screen_code.py только маршрутом скролла: там подсвечивались
macd() и строка издержек, здесь — rsi(), rsi_signal() и строка ffill().

Логика отрисовки импортируется, а не копируется: если поправить подсветку
синтаксиса в одном месте, второй выпуск не разъедется с первым.

Ничего снимать не нужно, данные не требуются. Нужен ffmpeg.
"""
import pathlib
import shutil
import subprocess
import tempfile

from PIL import ImageFont

import make_screen_code as base
import video

OUT = pathlib.Path("../выпуск-02-rsi/3-запись-экрана/screen-code.mp4")
AUDIO = pathlib.Path("../выпуск-02-rsi/2-озвучка-готовая/Блок-04.mp3")


def audio_seconds(path: pathlib.Path) -> float | None:
    """
    Длительность блока озвучки, под который делается запись.

    Раньше длительность была вписана в PLAN руками по оценке «слов в минуту».
    Оценка промахнулась: блок 4 вышел 63,6 секунды вместо расчётных 51, и
    картинка кончилась бы на двенадцать секунд раньше голоса. Теперь план
    растягивается под фактический файл.
    """
    if not path.exists() or shutil.which("ffprobe") is None:
        return None
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return None

# Блок 4 сценария идёт ~51 секунду. Сумма ниже — 52.
#
# (строка_в_фокусе, секунд_держать, подсветить_строку)
PLAN = [
    (86,   5.0, 86),    # "Here's the RSI itself. Six lines."
    (88,   4.0, None),  # delta / gain / loss
    (91,   6.0, 91),    # "Average gain..."
    (92,   3.0, 92),    # "...average loss..."
    (93,   3.0, 93),    # "...the ratio between them"
    (94,   3.0, 94),    # "squashed onto a zero to one hundred scale"
    (97,   4.0, 97),    # "And this is the signal."
    (105,  4.0, 105),   # "It goes long below thirty."
    (106,  4.0, 106),   # "It goes flat above seventy."
    # ↓ главный кадр выпуска: позиция держится МЕЖДУ порогами.
    #   Отсюда растут те самые 501 день в рынке во время обвала 2008-го.
    (107,  9.0, 107),   # "And in between, it holds whatever it was already holding."
    (156,  7.0, 156),   # "Signal on the close, fill on the next open."
]


def main():
    if shutil.which("ffmpeg") is None:
        raise SystemExit("нужен ffmpeg")

    lines = base.SRC.read_text(encoding="utf-8").splitlines(keepends=True)
    f = ImageFont.truetype(base.FONT, 26)
    fb = ImageFont.truetype(base.FONTB, 26)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="dv2_"))

    plan_total = sum(s for _, s, _ in PLAN)
    want = audio_seconds(AUDIO)
    k = want / plan_total if want else 1.0
    if want:
        print(f"  Блок-04.mp3: {want:.1f} с, план {plan_total:.0f} с -> растягиваю в {k:.2f} раза")
    else:
        print(f"  {AUDIO.name} не найден — оставляю план как есть, {plan_total:.0f} с")
    plan = [(t, s * k, h) for t, s, h in PLAN]

    MOVE = 1.1
    seq, idx, cur = [], 0, float(plan[0][0])

    for step, (target, secs, hl) in enumerate(plan):
        nmove = 0 if abs(target - cur) < 0.5 else int(MOVE * base.FPS)
        for i in range(nmove):          # не k — k занят коэффициентом растяжения
            t_ = (i + 1) / nmove
            t_ = t_ * t_ * (3 - 2 * t_)          # плавный старт и остановка
            pos = cur + (target - cur) * t_
            fp = tmp / f"{idx:05d}.png"
            base.render(lines, pos, hl, f, fb).save(fp)
            seq.append((fp, 1 / base.FPS))
            idx += 1
        hold = secs - nmove / base.FPS
        if hold > 0:                              # статика — один кадр на всю длину
            fp = tmp / f"{idx:05d}.png"
            base.render(lines, float(target), hl, f, fb).save(fp)
            seq.append((fp, hold))
            idx += 1
        cur = float(target)
        print(f"  шаг {step+1}/{len(plan)}: строка {target}, {secs:.1f} с")

    total = video.render(seq, OUT, fps=base.FPS)
    shutil.rmtree(tmp, ignore_errors=True)

    print(f"\nОтрисовано кадров: {idx} (вместо {int(total * base.FPS)})")
    print(f"Длительность: {total:.1f} с" + (f", Блок-04.mp3 — {want:.1f} с" if want else ""))
    print("Готово ->", OUT.resolve())


if __name__ == "__main__":
    main()
