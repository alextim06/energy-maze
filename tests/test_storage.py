"""Для каждой проверки создаём отдельную папку, поэтому рекорды игрока в безопасности."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import storage
from game import Game


class TestStorage(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.path = self.folder / "level.json"
        self.level = {
            "level": "1",
            "initialEnergy": 100,
            "energyDrain": 1,
            "map": ["#####", "#PCE#", "#####"],
            "lasers": [],
            "traps": [],
        }

    def test_named_level(self):
        """Название из JSON сохраняется, даже если файл называется иначе."""
        self.level["level"] = "Династия"
        storage.save_json(self.path, self.level)
        loaded = storage.load_level(self.path)
        self.assertEqual(loaded["level"], "Династия")

    def test_invalid_json(self):
        """У незаконченного JSON возникает ошибка разбора."""
        self.path.write_text('{"level":', encoding="utf-8")
        with self.assertRaises(json.JSONDecodeError):
            storage.load_level(self.path)

    def test_empty_level_name(self):
        """Одни пробелы не считаются названием."""
        self.level["level"] = "   "
        storage.save_json(self.path, self.level)
        with self.assertRaisesRegex(ValueError, "level"):
            storage.load_level(self.path)

    def test_map_shape(self):
        """Строки разной длины не образуют прямоугольную карту."""
        self.level["map"][0] = "####"
        storage.save_json(self.path, self.level)
        with self.assertRaises(ValueError):
            storage.load_level(self.path)

    def test_missing_laser(self):
        """У метки лазера на карте должно быть описание в lasers."""
        self.level["map"][1] = "#PLE#"
        storage.save_json(self.path, self.level)
        with self.assertRaises(ValueError):
            storage.load_level(self.path)

    def test_skip_broken_level(self):
        """Ошибка одного файла не мешает загрузке остальных."""
        storage.save_json(self.path, self.level)
        bad = self.folder / "broken.json"
        bad.write_text("{", encoding="utf-8")
        levels, errors = storage.scan_levels(self.folder)
        self.assertEqual(levels, [self.level])
        self.assertEqual(len(errors), 1)
        self.assertIn("broken.json", errors[0])

    def test_duplicate_name(self):
        """Две карты с одним названием не могут делить один рекорд."""
        storage.save_json(self.path, self.level)
        storage.save_json(self.folder / "copy.json", self.level)
        levels, errors = storage.scan_levels(self.folder)
        self.assertEqual(len(levels), 1)
        self.assertEqual(len(errors), 1)
        self.assertIn("повторяется", errors[0])

    def save_attempt(self, seconds, energy, hits):
        # Имитируем завершение попытки без ручного прохождения лабиринта.
        game = Game(self.level)
        game.time = seconds
        game.energy = energy
        game.hits = hits
        path = self.folder / "statistics.json"
        stats = storage.read_json(path, {})
        storage.record(stats, game, path)
        return storage.read_json(path, {})["1"]

    def test_best_time(self):
        """Результат за 25 секунд побеждает даже при меньшем заряде."""
        self.save_attempt(30, 80, 0)
        self.save_attempt(25, 50, 2)
        best = self.save_attempt(35, 95, 0)
        self.assertEqual(best, {"time": 25, "energy": 50, "hits": 2})

    def test_equal_time(self):
        """При равном времени сохраняется попытка с большим зарядом."""
        self.save_attempt(20, 30, 3)
        self.save_attempt(20, 60, 1)
        best = self.save_attempt(20, 40, 2)
        self.assertEqual(best, {"time": 20, "energy": 60, "hits": 1})
