"""
Data Verdict — сборка видео из кадров с точной длительностью.

Почему не concat-демуксер ffmpeg, как было раньше.

Список вида «file X.png / duration 2.5» выглядит очевидным решением, но врёт
на длительности, причём в обе стороны:

  · без `-t` последняя строка списка повторяет кадр без директивы duration,
    и ffmpeg дописывает лишний хвост — график блока 3 вышел 81 с вместо 67;
  · с `-t` и большим числом коротких записей (кадры движения по 1/30 с)
    демуксер теряет время на длинных статичных кусках — тот же график стал
    64,6 с, а запись кода 56,2 с вместо 63,6.

Проверено на синтетике: список из 33 кадров по 0,0333 с плюс статика 8 с,
повторённый дважды, даёт 10,2 с вместо 18,2. Ни `-vsync vfr`, ни `-fps_mode`
не помогают.

Поэтому кадры отдаются ffmpeg сырым потоком с постоянной частотой. Каждый
кадр пишется в трубу столько раз, сколько нужно секунд. Длительность тогда
равна числу кадров, делённому на FPS, — арифметика, а не догадки демуксера.

Уникальные кадры по-прежнему рисуются по одному разу: дублирование стоит
только протолкнуть готовые байты в трубу.

Два входа:

  render(frames, out)  — список готовых кадров (пути или PIL), как раньше;
                         годится для записей экрана, где кадров десятки.
  Stream(out, w, h)    — кадры отдаются по одному, сразу после отрисовки.

Stream появился из-за анимации выпуска 3: там на четыре блока приходится
больше двенадцати тысяч кадров, и складывать их на диск в виде PNG — это
пара гигабайт временных файлов плюс сжатие и обратное чтение на каждый кадр.
В трубу уходят сырые байты, диск не участвует вовсе.
"""
from __future__ import annotations

import pathlib
import shutil
import subprocess

from PIL import Image


def _encoder(out: pathlib.Path, w: int, h: int, fps: int, crf: int, preset: str):
    if shutil.which("ffmpeg") is None:
        raise SystemExit("нужен ffmpeg")
    out.parent.mkdir(parents=True, exist_ok=True)
    return subprocess.Popen(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps),
         "-i", "-",
         "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
         "-pix_fmt", "yuv420p", str(out)],
        stdin=subprocess.PIPE)


class Stream:
    """
    Приёмник кадров: пишет сырые RGB-байты в ffmpeg по мере отрисовки.

        s = video.Stream(path, 1920, 1080, fps=30)
        for ... : s.write(raw_rgb_bytes)
        seconds = s.close()

    Размер кадра задаётся при создании и дальше не меняется — ffmpeg уже
    запущен с этим -s, и кадр другого размера рассыпет всю дорожку. Поэтому
    длина каждой порции байт проверяется.
    """

    def __init__(self, out: pathlib.Path, w: int, h: int,
                 fps: int = 30, crf: int = 20, preset: str = "veryfast"):
        self.out, self.w, self.h, self.fps = pathlib.Path(out), w, h, fps
        self.expect = w * h * 3
        self.n = 0
        self.proc = _encoder(self.out, w, h, fps, crf, preset)

    def write(self, raw: bytes, times: int = 1):
        if len(raw) != self.expect:
            raise ValueError(
                f"кадр {len(raw)} байт, ожидалось {self.expect} "
                f"({self.w}x{self.h}x3) — размер фигуры изменился посреди блока")
        for _ in range(times):
            self.proc.stdin.write(raw)
        self.n += times
        return self.n

    def close(self) -> float:
        self.proc.stdin.close()
        self.proc.wait()
        if self.proc.returncode != 0:
            raise SystemExit(f"ffmpeg вернул код {self.proc.returncode}")
        return self.n / self.fps

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        try:
            self.close()
        except Exception:
            pass


def render(frames, out: pathlib.Path,
           fps: int = 30, crf: int = 20, preset: str = "veryfast") -> float:
    """
    frames: список (кадр, сколько секунд держать).
            Кадр — либо PIL.Image, либо путь к PNG на диске.

    Пути удобнее для длинных записей: кадр 1920x1080 занимает 6 МБ в памяти,
    и три сотни таких в списке — уже два гигабайта. С путями открывается
    только текущий.

    Возвращает фактическую длительность в секундах.
    """
    if shutil.which("ffmpeg") is None:
        raise SystemExit("нужен ffmpeg")
    if not frames:
        raise ValueError("нет кадров")

    def load(x):
        return x if isinstance(x, Image.Image) else Image.open(x)

    with load(frames[0][0]) as probe:
        w, h = probe.size
    counts = [max(1, round(secs * fps)) for _, secs in frames]
    total = sum(counts)

    out.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps),
         "-i", "-",
         "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
         "-pix_fmt", "yuv420p", str(out)],
        stdin=subprocess.PIPE)

    try:
        for (src, _), n in zip(frames, counts):
            im = load(src)
            raw = im.convert("RGB").tobytes()
            if not isinstance(src, Image.Image):
                im.close()
            for _ in range(n):
                proc.stdin.write(raw)
    finally:
        proc.stdin.close()
        proc.wait()

    if proc.returncode != 0:
        raise SystemExit(f"ffmpeg вернул код {proc.returncode}")
    return total / fps
