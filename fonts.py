"""
Data Verdict — поиск шрифтов, одинаково работающий на Windows, macOS и Linux.

Зачем понадобилось. Вся графика писалась там, где под рукой был Linux, и пути
к шрифтам попали в код абсолютными:

    /usr/share/fonts/truetype/liberation/LiberationSansNarrow-Bold.ttf

На Windows такого пути нет. PIL при этом не предупреждает, а падает, поэтому
превью и заставка просто не собирались. Matplotlib ведёт себя иначе — сыплет
findfont-предупреждениями и молча берёт свой шрифт, что хуже: картинка выходит,
но другой гарнитурой, и графика расходится с превью.

Здесь шрифт ищется по ролям, а не по путям. Для каждой роли задан список
кандидатов от предпочтительного к запасному; берётся первый найденный.

    from fonts import font_path
    f = ImageFont.truetype(font_path("narrow-bold"), 120)

Роли:
    mono         — код на экране
    narrow-bold  — крупные заголовки превью
    black        — сверхжирный для цифр
    bold         — подписи
    regular      — обычный текст

ЕДИНЫЙ ВИД. Если поставить Lato (бесплатный, fonts.google.com/specimen/Lato),
он подхватится первым во всех ролях кроме mono, и оформление будет одинаковым
на любой машине. Без него берётся ближайший системный, и это нормально —
просто вид слегка разойдётся между компьютерами.

MIT licence.
"""
from __future__ import annotations

import pathlib
import sys

# Каталоги, где лежат шрифты в разных системах
DIRS = [
    pathlib.Path("C:/Windows/Fonts"),
    pathlib.Path.home() / "AppData/Local/Microsoft/Windows/Fonts",
    pathlib.Path("/usr/share/fonts"),
    pathlib.Path("/usr/local/share/fonts"),
    pathlib.Path.home() / ".fonts",
    pathlib.Path.home() / ".local/share/fonts",
    pathlib.Path("/System/Library/Fonts"),
    pathlib.Path("/Library/Fonts"),
    pathlib.Path.home() / "Library/Fonts",
]

# Кандидаты по ролям: от желаемого к запасному
CANDIDATES = {
    "mono": [
        "JetBrainsMono-Regular.ttf", "CascadiaMono.ttf", "consola.ttf",
        "LiberationMono-Regular.ttf", "DejaVuSansMono.ttf", "cour.ttf",
        "Menlo.ttc", "Courier New.ttf",
    ],
    "mono-bold": [
        "JetBrainsMono-Bold.ttf", "CascadiaMono-Bold.ttf", "consolab.ttf",
        "LiberationMono-Bold.ttf", "DejaVuSansMono-Bold.ttf", "courbd.ttf",
    ],
    "narrow-bold": [
        "Lato-Black.ttf", "LiberationSansNarrow-Bold.ttf", "arialnb.ttf",
        "Bahnschrift.ttf", "seguibl.ttf", "arialbd.ttf",
        "DejaVuSansCondensed-Bold.ttf", "DejaVuSans-Bold.ttf",
    ],
    "black": [
        "Lato-Black.ttf", "seguibl.ttf", "arialbd.ttf", "Arial Black.ttf",
        "ariblk.ttf", "DejaVuSans-Bold.ttf",
    ],
    "bold": [
        "Lato-Bold.ttf", "segoeuib.ttf", "arialbd.ttf",
        "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf",
    ],
    "regular": [
        "Lato-Regular.ttf", "segoeui.ttf", "arial.ttf",
        "LiberationSans-Regular.ttf", "DejaVuSans.ttf",
    ],
}

_cache: dict[str, str] = {}
_index: dict[str, str] | None = None


def _build_index() -> dict[str, str]:
    """Один обход каталогов на весь запуск: имя файла -> полный путь."""
    global _index
    if _index is not None:
        return _index
    found: dict[str, str] = {}
    for d in DIRS:
        if not d.exists():
            continue
        try:
            for p in d.rglob("*"):
                if p.suffix.lower() in (".ttf", ".otf", ".ttc"):
                    found.setdefault(p.name.lower(), str(p))
        except (PermissionError, OSError):
            continue
    _index = found
    return found


def font_path(role: str) -> str:
    """Путь к файлу шрифта для роли. Падает с внятным сообщением, если пусто."""
    if role in _cache:
        return _cache[role]
    names = CANDIDATES.get(role)
    if not names:
        raise ValueError(f"неизвестная роль шрифта: {role}. "
                         f"Есть: {', '.join(CANDIDATES)}")
    index = _build_index()
    for n in names:
        hit = index.get(n.lower())
        if hit:
            _cache[role] = hit
            return hit
    raise SystemExit(
        f"не нашёл ни одного шрифта для роли «{role}».\n"
        f"Искал: {', '.join(names)}\n"
        f"Проще всего поставить Lato: https://fonts.google.com/specimen/Lato")


def family(role: str = "black") -> str:
    """Имя семейства для matplotlib — ему нужен не путь, а название."""
    p = pathlib.Path(font_path(role)).stem
    for suffix in ("-Black", "-Bold", "-Regular", "b", "bd", "bl"):
        if p.endswith(suffix):
            p = p[: -len(suffix)]
            break
    return p or "sans-serif"


if __name__ == "__main__":
    print(f"Система: {sys.platform}")
    print(f"Шрифтов найдено: {len(_build_index())}\n")
    for role in CANDIDATES:
        try:
            print(f"  {role:<12} {font_path(role)}")
        except SystemExit as e:
            print(f"  {role:<12} НЕ НАЙДЕН")
