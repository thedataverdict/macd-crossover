"""
Data Verdict — отрисовка «записи экрана» с кодом.
Делает MP4 1920x1080: плавный скролл по dataverdict.py с подсветкой ключевых строк.

    python make_screen_code.py

Ничего снимать не нужно. Данные не требуются.
"""
import pathlib, subprocess, shutil, tempfile
from PIL import Image, ImageDraw, ImageFont

SRC   = pathlib.Path("dataverdict.py")
OUT   = pathlib.Path("../выпуск-01-macd/3-запись-экрана/screen-code.mp4")
FPS   = 30
W, H  = 1920, 1080
LINEH = 34
TOP   = 96
# Шрифты ищутся по роли, а не по пути: абсолютные пути из Linux на Windows
# не существуют, и PIL на них падал. См. fonts.py
from fonts import font_path

FONT  = font_path("mono")
FONTB = font_path("mono-bold")

BG, PANEL, GUT = (13, 17, 23), (22, 27, 34), (48, 54, 61)
FG, DIM, KW, STR, NUM, FN, CMT = (201, 209, 217), (110, 118, 129), (255, 123, 114), \
    (165, 214, 255), (121, 192, 255), (210, 168, 255), (139, 148, 158)
HL, HLB = (29, 78, 60), (45, 212, 167)

KEYWORDS = {"def","return","if","else","elif","for","while","import","from","class","raise",
            "not","in","and","or","None","True","False","try","except","with","as","lambda"}

# сценарий: (строка_в_фокусе, секунд_держать, подсветить_строку)
PLAN = [
    (1,   6.0, None),   # заголовок файла
    (78,  8.0, None),   # run_single — загрузка и вход
    (66, 11.0, 67),     # индикатор
    (106, 7.0, 106),    # сигнал
    (129, 8.0, 129),    # <- строка издержек, начало
    (129,12.0, 131),    # держим на издержках
    (129, 6.0, None),
    (116,17.0, 116),    # shift(1) — no look-ahead
    (116, 8.0, None),
]


def tokens(line):
    """Очень простая подсветка: строки, числа, ключевые слова, комментарии, def-имена."""
    out, buf, i = [], "", 0
    if line.lstrip().startswith("#"):
        return [(line, CMT)]
    while i < len(line):
        c = line[i]
        if c in "\"'":
            if buf: out.append((buf, FG)); buf = ""
            q = c; j = i + 1
            while j < len(line) and line[j] != q: j += 1
            out.append((line[i:j+1], STR)); i = j + 1; continue
        if c == "#":
            if buf: out.append((buf, FG)); buf = ""
            out.append((line[i:], CMT)); return out
        if c.isalnum() or c == "_" or c == ".":
            buf += c; i += 1; continue
        if buf:
            col = KW if buf in KEYWORDS else (NUM if buf.replace(".","").replace("_","").isdigit() else FG)
            out.append((buf, col)); buf = ""
        out.append((c, FG)); i += 1
    if buf:
        col = KW if buf in KEYWORDS else (NUM if buf.replace(".","").replace("_","").isdigit() else FG)
        out.append((buf, col))
    return out


def render(lines, top_line, hl, f, fb):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 62], fill=PANEL)
    d.text((34, 20), "dataverdict.py", font=fb, fill=DIM)
    d.ellipse([W-70, 24, W-46, 48], outline=(45,212,167), width=2)
    d.text((W-320, 22), "DATA VERDICT", font=f, fill=DIM)
    d.rectangle([0, 62, 120, H], fill=(16, 21, 28))

    n_vis = (H - TOP) // LINEH + 1
    for k in range(n_vis):
        ln = int(top_line) + k
        if ln < 1 or ln > len(lines): continue
        y = TOP + k * LINEH - int((top_line % 1) * LINEH)
        if hl and ln == hl:
            d.rectangle([120, y - 6, W - 40, y + LINEH - 8], fill=HL)
            d.rectangle([120, y - 6, 126, y + LINEH - 8], fill=HLB)
        d.text((40, y), f"{ln:>3}", font=f, fill=GUT)
        x = 150
        for txt, col in tokens(lines[ln-1].rstrip("\n")):
            d.text((x, y), txt, font=f, fill=col)
            x += d.textlength(txt, font=f)
    return im


def main():
    if shutil.which("ffmpeg") is None:
        raise SystemExit("нужен ffmpeg")
    lines = SRC.read_text(encoding="utf-8").splitlines(keepends=True)
    f, fb = ImageFont.truetype(FONT, 26), ImageFont.truetype(FONTB, 26)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="dv_"))

    total = sum(s for _, s, _ in PLAN)
    MOVE = 1.1                      # секунд на доезд
    seq, idx, cur = [], 0, float(PLAN[0][0])

    for step, (target, secs, hl) in enumerate(PLAN):
        nmove = 0 if abs(target - cur) < 0.5 else int(MOVE * FPS)
        for k in range(nmove):       # кадры движения
            t_ = (k + 1) / nmove
            t_ = t_ * t_ * (3 - 2 * t_)
            pos = cur + (target - cur) * t_
            fp = tmp / f"{idx:05d}.png"; render(lines, pos, hl, f, fb).save(fp)
            seq.append((fp, 1 / FPS)); idx += 1
        hold = secs - nmove / FPS    # статичный хвост — один кадр на всю длину
        if hold > 0:
            fp = tmp / f"{idx:05d}.png"; render(lines, float(target), hl, f, fb).save(fp)
            seq.append((fp, hold)); idx += 1
        cur = float(target)
        print(f"  шаг {step+1}/{len(PLAN)}: строка {target}, {secs:.0f} с")

    lst = tmp / "list.txt"
    lst.write_text("".join(f"file '{fp.resolve()}'\nduration {d:.4f}\n" for fp, d in seq)
                   + f"file '{seq[-1][0].resolve()}'\n")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                    "-pix_fmt", "yuv420p", "-r", str(FPS), str(OUT)], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"\nОтрисовано кадров: {idx} (вместо {int(total*FPS)})")
    print("Готово ->", OUT.resolve())


if __name__ == "__main__":
    main()
