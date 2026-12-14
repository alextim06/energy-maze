"""Проверки загрузки уровней и сохранения результатов во временной папке."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import storage


class TestStorage(unittest.TestCase):
    def setUp(self):
        # У каждого теста своя папка. После проверки она удаляется.
        temp = TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.levels = self.folder / "levels"
        self.levels.mkdir()
        self.path = self.levels / "level_1.json"
        self.level = {
            "level": 1,
            "initialEnergy": 100,
            "energyDrain": 1,
            "map": ["#####", "#PCE#", "#####"],
            "lasers": [],
            "traps": [],
        }

        # Подменяем пути только на время теста. Настоящие файлы игрока не используются.
        self.stats_path = self.folder / "statistics.json"
        paths = patch.multiple(storage, STATS=self.stats_path, ROOT=self.folder)
        paths.start()
        self.addCleanup(paths.stop)

    def test_invalid_json(self):
        """Повреждённый JSON вызывает ошибку разбора."""
        self.path.write_text('{"level":', encoding="utf-8")
        with self.assertRaises(json.JSONDecodeError):
            storage.load_level(self.path)

    def test_empty_level_name(self):
        """Пустое название уровня недопустимо."""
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

    def test_skip_broken_level(self):
        """Одна испорченная карта не мешает загрузке исправной."""
        storage.save_json(self.path, self.level)
        bad = self.levels / "broken.json"
        bad.write_text("{", encoding="utf-8")
        levels, errors = storage.scan_levels()
        self.assertEqual(len(levels), 1)
        self.assertEqual(levels[0]["level"], "1")
        self.assertEqual(levels[0]["map"], self.level["map"])
        self.assertEqual(len(errors), 1)
        self.assertIn("broken.json", errors[0])

    def test_best_time(self):
        """Результаты берутся из самой быстрой попытки, даже если заряд ниже."""
        stats = {}
        # Для записи рекорда достаточно четырёх полей. Саму игру не запускаем.
        attempt = SimpleNamespace(level={"level": "1"}, time=30, energy=80, hits=0)
        storage.record(stats, attempt)
        self.assertEqual(storage.read_json(self.stats_path, {}), stats)
        self.assertEqual(stats["1"]["time"], 30)

        attempt.time, attempt.energy, attempt.hits = 25, 50, 2
        storage.record(stats, attempt)
        attempt.time, attempt.energy, attempt.hits = 35, 95, 0
        storage.record(stats, attempt)

        expected = {"1": {"time": 25, "energy": 50, "hits": 2}}
        self.assertEqual(stats, expected)
        self.assertEqual(storage.read_json(self.stats_path, {}), expected)

    def test_equal_time(self):
        """При равном времени выигрывает попытка с большим зарядом."""
        stats = {}
        attempt = SimpleNamespace(level={"level": "1"}, time=20, energy=30, hits=3)
        storage.record(stats, attempt)
        attempt.energy, attempt.hits = 60, 1
        storage.record(stats, attempt)
        attempt.energy, attempt.hits = 40, 2
        storage.record(stats, attempt)

        expected = {"1": {"time": 20, "energy": 60, "hits": 1}}
        self.assertEqual(storage.read_json(self.stats_path, {}), expected)
