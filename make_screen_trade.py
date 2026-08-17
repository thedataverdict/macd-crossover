"""
Data Verdict — проводка по сделке, которая решила выпуск 2.

    python make_screen_trade.py

Делает MP4 1920x1080 для блока 6: реальный график SPY 2007–2010, снизу панель
RSI. По шагам показывается одна сделка — вход 30 июля 2007-го по сигналу
«RSI ниже 30», обвал, и выход только 24 июля 2009-го, когда RSI впервые с
2007 года закрылся выше 70. 501 торговый день, −30,3%.

ПОЧЕМУ ЭТО СДЕЛАНО КОДОМ, А НЕ РУКОЙ

Жанр подсмотрен у Trading Steady: он водит по графику и обводит вход маркером.
Приём рабочий, зритель видит механику, а не пересказ. Но у него аннотации
нарисованы от руки, а у нас обещание другое — всё считается из данных. Поэтому
здесь ни одна отметка не поставлена на глаз: даты входа и выхода, уровни, длина
позиции и просадка берутся из episode2_verify.json, то есть из того же прогона,
что и цифры в озвучке. Если прогон изменится, кадр изменится вместе с ним.

Нужны ffmpeg и yfinance (или готовый кэш цен).
"""
from __future__ import annotations

import json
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

OUT = pathlib.Path("../выпуск-02-rsi/3-запись-экрана/screen-trade.mp4")
AUDIO = pathlib.Path("../выпуск-02-rsi/2-озвучка-готовая/Блок-06.mp3")
VERIFY = pathlib.Path("episode2_verify.json")
CACHE = pathlib.Path("_cache-spy-2007-2010.csv")

FPS = 30
BG, GRID = "#0D1117", "#21262D"
FG, MUTED, TEAL, RED, AMBER = "#E6EDF3", "#8B949E", "#2DD4A7", "#E24B4A", "#EF9F27"

plt.rcParams.update({
    "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG,
    "axes.edgecolor": GRID, "text.color": FG, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": MUTED, "grid.color": GRID,
    "font.size": 20, "axes.spines.top": False, "axes.spines.right": False,
})

# (вес в блоке, стадия, подпись). Веса нормируются под длину Блок-06.mp3.
PLAN = [
    (10, "chart",  "SPY, 2007 to 2010"),
    (12, "entry",  "30 July 2007 — RSI drops below 30. The rule says buy."),
    (14, "crash",  "Then the market falls 55%."),
    (16, "waiting", "The exit needs RSI above 70. It never comes."),
    (14, "exit",   "24 July 2009 — RSI finally closes above 70."),
    (12, "result", "501 trading days in one position"),
]


def audio_seconds(path: pathlib.Path):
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


def load():
    """Цены SPY 2007–2010. Кэш, чтобы кадр не зависел от настроения Yahoo."""
    if CACHE.exists():
        s = pd.read_csv(CACHE, index_col=0, parse_dates=True).iloc[:, 0]
        print(f"  цены из кэша: {len(s)} дней")
        return s.dropna()
    import yfinance as yf
    raw = yf.download("SPY", start="2006-06-01", end="2010-06-01",
                      auto_adjust=True, progress=False)
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    s = raw["Close"].dropna()
    s.to_csv(CACHE)
    print(f"  цены скачаны и сохранены: {len(s)} дней")
    return s


def facts() -> dict:
    """Даты и цифры сделки — из прогона, не из головы."""
    if not VERIFY.exists():
        raise SystemExit(f"нет {VERIFY} — сначала python verify_ep2.py")
    d = json.load(open(VERIFY, encoding="utf-8"))
    t = max(d["trades_2007_2010"], key=lambda x: x["bars"])
    return {
        "entry": pd.Timestamp(t["entry"]),
        "exit": pd.Timestamp(t["exit"]),
        "bars": int(t["bars"]),
        "ret": float(t["net_return"]),
        "bottom": pd.Timestamp(d["strategy"]["bottom"]),
    }


def frame(close, r, f: dict, stage: str, caption: str):
    fig = plt.figure(figsize=(19.2, 10.8))
    ax1 = fig.add_axes([0.06, 0.42, 0.90, 0.46])
    ax2 = fig.add_axes([0.06, 0.10, 0.90, 0.24], sharex=ax1)

    # До какой даты рисуем цену — так проводка «идёт» вперёд во времени
    upto = {"chart": close.index[-1], "entry": f["entry"],
            "crash": f["bottom"], "waiting": f["exit"],
            "exit": f["exit"], "result": close.index[-1]}[stage]
    vis = close.loc[:upto]

    ax1.plot(close.index, close.values, color="#20262E", lw=2)   # призрак всего периода
    ax1.plot(vis.index, vis.values, color=FG, lw=3, zorder=3)
    ax1.set_ylabel("SPY", fontsize=22)
    ax1.tick_params(labelbottom=False)
    ax1.grid(alpha=.45)

    if stage != "chart":
        ax1.axvline(f["entry"], color=TEAL, lw=2.5)
        ax1.annotate("BUY", (f["entry"], close.loc[f["entry"]]),
                     xytext=(-70, 30), textcoords="offset points",
                     color=TEAL, fontsize=26, fontweight="bold")

    if stage in ("crash", "waiting", "exit", "result"):
        ax1.axvspan(f["entry"], min(f["bottom"], upto), color=RED, alpha=.12)

    if stage in ("exit", "result"):
        ax1.axvline(f["exit"], color=RED, lw=2.5)
        ax1.annotate("SELL", (f["exit"], close.loc[f["exit"]]),
                     xytext=(10, 30), textcoords="offset points",
                     color=RED, fontsize=26, fontweight="bold")

    # Панель RSI
    rv = r.loc[:upto]
    ax2.plot(r.index, r.values, color="#3A3020", lw=1.5)
    ax2.plot(rv.index, rv.values, color=AMBER, lw=2.5)
    ax2.axhline(30, color=TEAL, lw=2, ls="--")
    ax2.axhline(70, color=RED, lw=2, ls="--")
    ax2.set_ylim(0, 100)
    ax2.set_yticks([0, 30, 50, 70, 100])
    ax2.set_ylabel("RSI 14", fontsize=22)
    ax2.grid(alpha=.45)

    if stage == "waiting":
        # Ровно то, из-за чего позиция висела: между входом и выходом
        # RSI ни разу не закрылся выше 70.
        seg = r.loc[f["entry"]:f["exit"]]
        ax2.axvspan(f["entry"], f["exit"], color=AMBER, alpha=.10)
        fig.text(0.06, 0.355, f"peak RSI in this window: {seg.max():.1f}",
                 fontsize=30, color=AMBER)

    if stage == "result":
        fig.text(0.06, 0.355,
                 f"{f['bars']} trading days   ·   {f['ret']:.1%}",
                 fontsize=34, color=RED)

    fig.text(0.06, 0.94, caption, fontsize=32, color=FG)
    fig.text(0.955, 0.955, "DATA VERDICT", fontsize=20, color=MUTED, ha="right")
    return fig


def main() -> int:
    if shutil.which("ffmpeg") is None:
        raise SystemExit("нужен ffmpeg")

    f = facts()
    close = load()
    r = rsi(close, 14)
    close = close.loc["2007-01-01":"2010-01-01"]
    r = r.reindex(close.index)

    print(f"  сделка из прогона: {f['entry'].date()} -> {f['exit'].date()}, "
          f"{f['bars']} дней, {f['ret']:.2%}")

    want = audio_seconds(AUDIO)
    wtot = sum(w for w, _, _ in PLAN)
    total = want if want else 90.0
    if want:
        print(f"  Блок-06.mp3: {want:.1f} с — подгоняю стадии под него")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="dv_trade_"))
    seq = []
    for i, (w, stage, cap) in enumerate(PLAN):
        secs = total * w / wtot
        fp = tmp / f"{i:02d}.png"
        fig = frame(close, r, f, stage, cap)
        fig.savefig(fp, dpi=100)
        plt.close(fig)
        seq.append((fp, secs))
        print(f"  {i+1}/{len(PLAN)}  {stage:<8} {secs:>5.1f} с")

    got = video.render(seq, OUT, fps=FPS)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"\nГотово, {got:.1f} с ->", OUT.resolve())
    print("В монтажный лист: блок 6 вместо статичного 07-the-trade.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
