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


def load_level(path):
    level = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(level, dict):
        raise ValueError("Ожидался объект JSON")
    name = level.get("level")
    if not isinstance(name, (str, int)) or not str(name).strip():
        raise ValueError("Пустое или некорректное поле level")
    level["level"] = str(name).strip()
    rows = level["map"]
    if not rows or not all(isinstance(row, str) and len(row) == len(rows[0]) for row in rows):
        raise ValueError("Карта должна быть прямоугольной")
    cells = "".join(rows)
    if set(cells) - set("#.PCBLTE") or cells.count("P") != 1 or cells.count("E") != 1:
        raise ValueError("Проверь символы карты, старт и выход")
    if not 0 < level["initialEnergy"] <= 100 or not level["energyDrain"] >= 0:
        raise ValueError("Некорректные параметры энергии")

    lasers = set()
    for laser in level["lasers"]:
        if laser["direction"] not in ("h", "v") or not isinstance(laser.get("offset", 0), (int, float)):
            raise ValueError("Проверь параметры лазера")
        lasers.add(tuple(laser["position"]))
    traps = set()
    for trap in level["traps"]:
        traps.add(tuple(trap["start"]))
        x, y = trap["end"]
        if not (0 <= x < len(rows[0]) and 0 <= y < len(rows) and rows[y][x] != "#"):
            raise ValueError("Недопустимый конец маршрута ловушки")
    for symbol, points, key in [("L", lasers, "lasers"), ("T", traps, "traps")]:
        expected = {(x, y) for y, row in enumerate(rows) for x, cell in enumerate(row) if cell == symbol}
        if points != expected or len(points) != len(level[key]):
            raise ValueError(f"Метки {symbol} не совпадают с {key}")
    return level


def scan_levels():
    levels = []
    errors = []
    for path in sorted((ROOT / "levels").glob("*.json")):
        try:
            level = load_level(path)
            if any(item["level"] == level["level"] for item in levels):
                raise ValueError("Название уровня повторяется")
            levels.append(level)
        except (ValueError, KeyError, TypeError, OSError, IndexError) as error:
            errors.append(f"{path.name} — {error}")
    return levels, errors


def record(stats, game):
    name = game.level["level"]
    old = stats.get(name)
    time = round(game.time, 2)
    energy = round(game.energy, 2)
    if not old or time < old["time"] or (time == old["time"] and energy > old["energy"]):
        stats[name] = {"time": time, "energy": energy, "hits": game.hits}
        save_json(STATS, stats)
