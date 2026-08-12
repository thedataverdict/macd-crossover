"""
Data Verdict — отрисовка «записи экрана» с графиком MACD для блока 3.

    python make_screen_chart.py

Делает MP4 1920x1080 на 70 секунд: график цены, поверх него по очереди
появляются скользящие средние, панель MACD, сигнальная линия и точки пересечения.
Снимать ничего не нужно.
"""
import pathlib, shutil, subprocess, tempfile
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = pathlib.Path("../выпуск-01-macd/3-запись-экрана/screen-chart.mp4")
FPS = 30
BG, PANEL, GRID = "#0D1117", "#161B22", "#21262D"
FG, MUTED, TEAL, RED, AMBER = "#E6EDF3", "#8B949E", "#2DD4A7", "#E24B4A", "#EF9F27"
TICKER, WINDOW = "SPY", 320          # сколько дней показываем

plt.rcParams.update({
    "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG,
    "axes.edgecolor": GRID, "text.color": FG, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "grid.color": GRID,
    "font.size": 20, "axes.spines.top": False, "axes.spines.right": False,
})

# (секунд, что показано, подпись)
PLAN = [
    (8,  "price",  "Price"),
    (12, "emas",   "Two moving averages: fast 12, slow 26"),
    (12, "macd",   "MACD line = fast − slow"),
    (12, "signal", "Signal line = 9-day average of MACD"),
    (14, "cross",  "Crossovers"),
    (12, "trades", "Buy above, flat below"),
]


def load():
    import yfinance as yf
    raw = yf.download(TICKER, start="2021-01-01", end="2023-01-01",
                      auto_adjust=True, progress=False)
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    return raw["Close"].dropna()


def frame(close, stage, caption):
    fig = plt.figure(figsize=(19.2, 10.8))
    ax1 = fig.add_axes([0.06, 0.42, 0.90, 0.46])
    ax2 = fig.add_axes([0.06, 0.10, 0.90, 0.24], sharex=ax1)

    ef = close.ewm(span=12, adjust=False).mean()
    es = close.ewm(span=26, adjust=False).mean()
    line = ef - es
    sig = line.ewm(span=9, adjust=False).mean()
    up = (line > sig)
    cross = up.ne(up.shift(1)) & up.notna()
    cross.iloc[0] = False

    ax1.plot(close.index, close.values, color=FG, lw=3, zorder=3)
    if stage in ("emas", "macd", "signal", "cross", "trades"):
        ax1.plot(ef.index, ef.values, color=TEAL, lw=2.4, label="EMA 12")
        ax1.plot(es.index, es.values, color=AMBER, lw=2.4, label="EMA 26")
        ax1.legend(frameon=False, fontsize=24, loc="upper left")
    if stage == "trades":
        for d in close.index[cross & up]:
            ax1.axvline(d, color=TEAL, lw=1.6, alpha=.55)
        for d in close.index[cross & ~up]:
            ax1.axvline(d, color=RED, lw=1.6, alpha=.55)
    ax1.grid(alpha=.45); ax1.set_ylabel("SPY", fontsize=22)
    ax1.tick_params(labelbottom=False)

    ax2.axhline(0, color=GRID, lw=2)
    if stage in ("macd", "signal", "cross", "trades"):
        ax2.plot(line.index, line.values, color=TEAL, lw=3, label="MACD")
    if stage in ("signal", "cross", "trades"):
        ax2.plot(sig.index, sig.values, color=RED, lw=2.6, label="Signal")
    if stage in ("cross", "trades"):
        ax2.scatter(line.index[cross], line.values[cross], s=180, color=FG, zorder=5)
    if stage in ("macd", "signal", "cross", "trades"):
        ax2.legend(frameon=False, fontsize=24, loc="upper left")
    ax2.grid(alpha=.45)
    if stage == "price":
        ax2.set_visible(False)

    fig.text(0.06, 0.94, caption, fontsize=34, color=FG)
    fig.text(0.955, 0.955, "DATA VERDICT", fontsize=20, color=MUTED, ha="right")
    return fig


def main():
    if shutil.which("ffmpeg") is None:
        raise SystemExit("нужен ffmpeg")
    close = load().tail(WINDOW)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="dv_"))

    seq = []
    for i, (secs, stage, cap) in enumerate(PLAN):
        fp = tmp / f"{i:03d}.png"
        fig = frame(close, stage, cap); fig.savefig(fp, dpi=100); plt.close(fig)
        seq.append((fp, secs))
        print(f"  {i+1}/{len(PLAN)}  {stage:<7} {secs} с")

    lst = tmp / "list.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\nduration {d}\n" for p, d in seq)
                   + f"file '{seq[-1][0].resolve()}'\n")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                    "-pix_fmt", "yuv420p", "-r", str(FPS), str(OUT)], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"\nГотово, {sum(s for s, _, _ in PLAN)} с ->", OUT.resolve())


if __name__ == "__main__":
    main()
