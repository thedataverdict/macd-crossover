"""
Data Verdict — «запись экрана» с графиком RSI для блока 3 ВЫПУСКА 2.

    python make_screen_chart2.py

Делает MP4 1920x1080 на 56 секунд: цена сверху, панель RSI снизу, по очереди
появляются линии 30 и 70, затем подсвечиваются зоны перепроданности и
перекупленности.

Главная задача кадра — показать, насколько РЕДКО RSI заходит ниже 30.
В сценарии это ключевая цифра: 104 дня из 5 282, то есть 2% времени.
Поэтому окно берётся с обвалом 2022 года — иначе за пару лет спокойного
рынка сигнала не будет вовсе, и зритель решит, что график сломан.

Снимать ничего не нужно. Нужны yfinance и ffmpeg.
"""
import pathlib
import shutil
import subprocess
import tempfile

import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from dataverdict import rsi
import video

OUT = pathlib.Path("../выпуск-02-rsi/3-запись-экрана/screen-chart.mp4")
AUDIO = pathlib.Path("../выпуск-02-rsi/2-озвучка-готовая/Блок-03.mp3")
FPS = 30


def audio_seconds(path: pathlib.Path):
    """
    Длительность блока, под который делается запись.

    Раньше длительности стадий были вписаны руками по оценке «слов в минуту».
    Оценка промахнулась: блок 3 вышел 67 секунд вместо расчётных 56, и картинка
    кончилась бы на одиннадцать секунд раньше голоса. Теперь план растягивается
    под фактический файл.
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


BG, GRID = "#0D1117", "#21262D"
FG, MUTED, TEAL, RED, AMBER = "#E6EDF3", "#8B949E", "#2DD4A7", "#E24B4A", "#EF9F27"
TICKER, WINDOW, PERIOD = "SPY", 320, 14

plt.rcParams.update({
    "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG,
    "axes.edgecolor": GRID, "text.color": FG, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "grid.color": GRID,
    "font.size": 20, "axes.spines.top": False, "axes.spines.right": False,
})

# (секунд, стадия, подпись).  Блок 3 сценария идёт 56 секунд.
PLAN = [
    (8,  "price",      "Price"),
    (12, "rsi",        "RSI 14 — one number between 0 and 100"),
    (10, "zones",      "Oversold below 30, overbought above 70"),
    (12, "oversold",   "Below 30 — the signal you're told to wait for"),
    (14, "overbought", "Above 70 — the exit"),
]


CACHE = pathlib.Path("_cache-spy-2021-2023.csv")


def load():
    """
    Цены SPY за 2021–2023. Первый прогон качает, дальше берёт из кэша.

    Кэш нужен по двум причинам. Во-первых, кадр можно переделывать (сменить
    окно, подписи, тайминги) без сети. Во-вторых, картинка перестаёт зависеть
    от того, что Yahoo решит отдать сегодня: если провайдер пересмотрит
    историю, видео и цифры в сценарии разъедутся молча.

    Файл можно смело коммитить — это публичные дневные цены одного ETF.
    """
    if CACHE.exists():
        s = pd.read_csv(CACHE, index_col=0, parse_dates=True).iloc[:, 0]
        print(f"  цены из кэша: {len(s)} дней, {CACHE.name}")
        return s.dropna()

    import yfinance as yf
    raw = yf.download(TICKER, start="2021-01-01", end="2023-01-01",
                      auto_adjust=True, progress=False)
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    s = raw["Close"].dropna()
    s.to_csv(CACHE)
    print(f"  цены скачаны и сохранены в {CACHE.name}: {len(s)} дней")
    return s


def frame(close, r, stage, caption):
    fig = plt.figure(figsize=(19.2, 10.8))
    ax1 = fig.add_axes([0.06, 0.42, 0.90, 0.46])
    ax2 = fig.add_axes([0.06, 0.10, 0.90, 0.24], sharex=ax1)

    lo, hi = r < 30, r > 70

    ax1.plot(close.index, close.values, color=FG, lw=3, zorder=3)
    if stage == "oversold":
        for d in close.index[lo]:
            ax1.axvline(d, color=TEAL, lw=2.0, alpha=.5)
    if stage == "overbought":
        for d in close.index[lo]:
            ax1.axvline(d, color=TEAL, lw=1.4, alpha=.25)
        for d in close.index[hi]:
            ax1.axvline(d, color=RED, lw=2.0, alpha=.5)
    ax1.grid(alpha=.45)
    ax1.set_ylabel("SPY", fontsize=22)
    ax1.tick_params(labelbottom=False)

    if stage == "price":
        ax2.set_visible(False)
    else:
        ax2.plot(r.index, r.values, color=AMBER, lw=3)
        ax2.set_ylim(0, 100)
        ax2.set_yticks([0, 30, 50, 70, 100])
        ax2.set_ylabel("RSI 14", fontsize=22)
        if stage in ("zones", "oversold", "overbought"):
            ax2.axhline(30, color=TEAL, lw=2.2, ls="--")
            ax2.axhline(70, color=RED, lw=2.2, ls="--")
        if stage in ("oversold", "overbought"):
            ax2.fill_between(r.index, 0, 30, where=lo, color=TEAL, alpha=.30)
        if stage == "overbought":
            ax2.fill_between(r.index, 70, 100, where=hi, color=RED, alpha=.30)
        ax2.grid(alpha=.45)

    # Счётчик редкости — то, ради чего этот кадр вообще существует
    if stage == "oversold":
        n, tot = int(lo.sum()), len(r)
        fig.text(0.06, 0.355, f"{n} days out of {tot} — {n/tot:.1%} of the time",
                 fontsize=30, color=TEAL)
    if stage == "overbought":
        n, tot = int(hi.sum()), len(r)
        fig.text(0.06, 0.355, f"{n} days out of {tot} — {n/tot:.1%} of the time",
                 fontsize=30, color=RED)

    fig.text(0.06, 0.94, caption, fontsize=34, color=FG)
    fig.text(0.955, 0.955, "DATA VERDICT", fontsize=20, color=MUTED, ha="right")
    return fig


def main():
    if shutil.which("ffmpeg") is None:
        raise SystemExit("нужен ffmpeg")

    close = load()
    r = rsi(close, PERIOD).tail(WINDOW)      # RSI считаем по всей истории,
    close = close.tail(WINDOW)               # показываем только хвост —
    r = r.reindex(close.index)               # иначе первые 14 баров были бы мусором

    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="dv2c_"))

    plan_total = sum(s for s, _, _ in PLAN)
    want = audio_seconds(AUDIO)
    k = want / plan_total if want else 1.0
    if want:
        print(f"  Блок-03.mp3: {want:.1f} с, план {plan_total:.0f} с -> растягиваю в {k:.2f} раза")
    else:
        print(f"  {AUDIO.name} не найден — оставляю план как есть, {plan_total:.0f} с")

    seq = []
    for i, (secs, stage, cap) in enumerate(PLAN):
        secs = secs * k
        fp = tmp / f"{i:03d}.png"
        fig = frame(close, r, stage, cap)
        fig.savefig(fp, dpi=100)
        plt.close(fig)
        seq.append((fp, secs))
        print(f"  {i+1}/{len(PLAN)}  {stage:<11} {secs:.1f} с")

    lo_n, hi_n = int((r < 30).sum()), int((r > 70).sum())
    print(f"\n  В показанном окне: ниже 30 — {lo_n} дней, выше 70 — {hi_n} дней")
    if lo_n == 0:
        print("  ⚠ ниже 30 не заходил ни разу — сдвинь окно, кадр будет пустым")

    total = video.render(seq, OUT, fps=FPS)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"\nГотово, {total:.1f} с" + (f" (Блок-03.mp3 — {want:.1f} с)" if want else ""), "->", OUT.resolve())


if __name__ == "__main__":
    main()
