"""Загрузка карт, настроек и лучших результатов."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATS = ROOT / "statistics.json"
SETTINGS = ROOT / "settings.json"


def read_json(path, default):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return default


def save_json(path, data):
    text = json.dumps(data, ensure_ascii=False, indent=2)
    path.write_text(text, encoding="utf-8")


def check_map(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Карта должна быть списком строк")
    for row in rows:
        if not isinstance(row, str) or len(row) != len(rows[0]):
            raise ValueError("Карта должна быть прямоугольной")
        for symbol in row:
            if symbol not in "#.PCBLTE":
                raise ValueError(f"Неизвестный символ {symbol}")

    cells = "".join(rows)
    if cells.count("P") != 1 or cells.count("E") != 1:
        raise ValueError("Нужны один старт и один выход")


def check_hazards(level):
    rows = level["map"]
    # Собираем позиции с карты. Каждую метку нужно описать в JSON ровно один раз.
    lasers = []
    traps = []
    for y, row in enumerate(rows):
        for x, symbol in enumerate(row):
            if symbol == "L":
                lasers.append([x, y])
            if symbol == "T":
                traps.append([x, y])

    for laser in level["lasers"]:
        if laser["position"] not in lasers or laser["direction"] not in ("h", "v"):
            raise ValueError("Проверь позицию и направление лазера")
        if not isinstance(laser.get("offset", 0), (int, float)):
            raise ValueError("Смещение лазера должно быть числом")
        lasers.remove(laser["position"])

    for trap in level["traps"]:
        if trap["start"] not in traps:
            raise ValueError("Проверь начало маршрута ловушки")
        traps.remove(trap["start"])
        x, y = trap["end"]
        if not (0 <= x < len(rows[0]) and 0 <= y < len(rows)):
            raise ValueError("Маршрут ловушки выходит за карту")
        if rows[y][x] == "#":
            raise ValueError("Маршрут ловушки заканчивается в стене")

    if lasers or traps:
        raise ValueError("Не все метки L и T описаны в файле")


def load_level(path):
    level = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(level, dict):
        raise ValueError("Ожидался объект JSON")

    name = level.get("level")
    if type(name) not in (str, int) or not str(name).strip():
        raise ValueError("Пустое или некорректное поле level")
    level["level"] = str(name).strip()
    if not 0 < level["initialEnergy"] <= 100 or not level["energyDrain"] >= 0:
        raise ValueError("Некорректные параметры энергии")
    check_map(level["map"])
    check_hazards(level)
    return level


def scan_levels(folder=None):
    if folder is None:
        folder = ROOT / "levels"
    levels = []
    names = []
    errors = []
    for path in sorted(folder.glob("*.json")):
        try:
            level = load_level(path)
            if level["level"] in names:
                raise ValueError("Название уровня повторяется")
            names.append(level["level"])
            levels.append(level)
        except (ValueError, KeyError, TypeError, OSError, IndexError) as error:
            errors.append(f"{path.name} — {error}")
    return levels, errors


def record(stats, game, path=None):
    """Сохраняем одну лучшую попытку для каждого уровня."""
    if path is None:
        path = STATS
    name = game.level["level"]
    time = round(game.time, 2)
    energy = round(game.energy, 2)
    old = stats.get(name)
    if old:
        if time > old["time"]:
            return
        if time == old["time"] and energy <= old["energy"]:
            return

    stats[name] = {"time": time, "energy": energy, "hits": game.hits}
    save_json(path, stats)
