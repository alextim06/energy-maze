"""Проверки правил игры без запуска PyQt6."""

import unittest
from math import hypot

from game import Game, center


class TestGame(unittest.TestCase):
    def setUp(self):
        # Перед каждым тестом создаём новую попытку на небольшой учебной карте.
        # Обычный расход отключён, чтобы было проще проверить урон и зарядку.
        self.game = Game({
            "level": "Тест",
            "initialEnergy": 100,
            "energyDrain": 0,
            "map": [
                "#########",
                "#P..C.CE#",
                "#...#...#",
                "#B..L...#",
                "#.......#",
                "#T......#",
                "#########",
            ],
            "lasers": [{"position": [4, 3], "direction": "v"}],
            "traps": [{"start": [1, 5], "end": [6, 5]}],
        })

    def stand_on(self, column, row):
        """Ставим робота в клетку и даём игре проверить столкновения."""
        self.game.x, self.game.y = center(column, row)
        self.game.update(0.01, 0, 0)

    def test_initial_state(self):
        """В начале попытки есть 100 энергии, время и попадания обнулены."""
        self.assertEqual(self.game.energy, 100)
        self.assertEqual(self.game.time, 0)
        self.assertEqual(self.game.hits, 0)
        self.assertEqual(self.game.state, "playing")

    def test_energy_drain(self):
        """За две секунды при расходе 1,5 в секунду робот теряет 3 единицы."""
        self.game.level["energyDrain"] = 1.5
        for _ in range(120):
            self.game.update(1 / 60, 0, 0)
        self.assertAlmostEqual(self.game.time, 2)
        self.assertAlmostEqual(self.game.energy, 97)

    def test_diagonal_speed(self):
        """За 0,2 секунды робот по диагонали проходит 24 пикселя."""
        x, y = self.game.x, self.game.y
        self.game.update(0.2, 1, 1)
        dx = self.game.x - x
        dy = self.game.y - y
        self.assertGreater(dx, 0)
        self.assertAlmostEqual(dx, dy)
        self.assertAlmostEqual(hypot(dx, dy), 24)

    def test_wall_stops_robot(self):
        """При движении влево робот доходит до стены и останавливается."""
        for _ in range(60):
            self.game.update(1 / 60, -1, 0)
        # Правая граница стены находится на x = 40, половина ширины робота равна 12.
        self.assertEqual(self.game.x, 52)

    def test_laser_damage(self):
        """Активный лазер отнимает 15 единиц энергии."""
        self.stand_on(4, 3)
        self.assertEqual(self.game.energy, 85)
        self.assertEqual(self.game.hits, 1)

    def test_laser_warning(self):
        """Жёлтый пунктир безопасен вплоть до включения луча."""
        self.game.x, self.game.y = center(4, 3)
        self.game.time = 2
        self.assertFalse(self.game.laser_active(0))
        self.assertFalse(self.game.laser_warning(0))
        self.game.time = 3.5
        self.game.update(0.25, 0, 0)
        self.assertTrue(self.game.laser_warning(0))
        self.assertEqual(self.game.hits, 0)
        self.game.update(0.25, 0, 0)
        self.assertFalse(self.game.laser_warning(0))
        self.assertEqual(self.game.hits, 1)

    def test_trap_damage(self):
        """Столкновение с движущейся ловушкой отнимает 20 единиц."""
        self.game.x, self.game.y = center(1, 5)
        self.game.update(0.1, 0, 0)
        self.assertEqual(self.game.energy, 80)
        self.assertEqual(self.game.hits, 1)

    def test_trap_turns(self):
        """Дойдя до конца маршрута, ловушка начинает двигаться обратно."""
        trap = self.game.traps[0]
        # Пять клеток по 40 пикселей при скорости 80 пикселей в секунду.
        trap.move(2.5)
        self.assertEqual((trap.x, trap.y), center(6, 5))
        trap.move(0.5)
        self.assertEqual((trap.x, trap.y), center(5, 5))

    def test_immunity(self):
        """После ловушки лазер не наносит повторный урон в течение секунды."""
        self.game.x, self.game.y = center(1, 5)
        self.game.update(0.1, 0, 0)
        self.game.x, self.game.y = center(4, 3)
        self.game.update(0.75, 0, 0)
        self.assertEqual(self.game.energy, 80)
        self.assertEqual(self.game.hits, 1)
        self.game.update(0.25, 0, 0)
        self.assertEqual(self.game.energy, 65)
        self.assertEqual(self.game.hits, 2)

    def test_charge_once(self):
        """Станция даёт 30 единиц только при первом посещении."""
        self.game.energy = 40
        self.stand_on(1, 3)
        self.assertEqual(self.game.energy, 70)
        self.stand_on(2, 3)
        self.stand_on(1, 3)
        self.assertEqual(self.game.energy, 70)

    def test_charge_limit(self):
        """Энергия после зарядки не превышает 100."""
        self.game.energy = 94
        self.stand_on(1, 3)
        self.assertEqual(self.game.energy, 100)

    def test_full_battery(self):
        """При полном заряде станция остаётся доступной."""
        self.stand_on(1, 3)
        self.assertTrue(self.game.stations[center(1, 3)])

    def test_collect_crystal(self):
        """Кристалл исчезает один раз и не пополняет запас энергии."""
        self.game.energy = 50
        self.stand_on(4, 1)
        self.game.update(0.01, 0, 0)
        self.assertEqual(self.game.total, 2)
        self.assertEqual(self.game.crystals, [center(6, 1)])
        self.assertEqual(self.game.energy, 50)
        self.assertTrue(self.game.blocked(*self.game.exit))

    def test_exit_and_victory(self):
        """Последний кристалл открывает дверь, а вход в неё завершает уровень."""
        self.assertTrue(self.game.blocked(*self.game.exit))
        self.stand_on(4, 1)
        self.stand_on(6, 1)
        self.assertFalse(self.game.blocked(*self.game.exit))
        self.assertEqual(self.game.state, "playing")
        self.stand_on(7, 1)
        self.assertEqual(self.game.state, "won")

    def test_defeat(self):
        """После разрядки энергия равна нулю, время больше не идёт."""
        self.game.energy = 1
        self.game.level["energyDrain"] = 2
        self.game.update(0.75, 0, 0)
        self.assertEqual(self.game.energy, 0)
        self.assertEqual(self.game.state, "lost")
        self.game.update(0.1, 1, 0)
        self.assertEqual(self.game.time, 0.75)

    def test_no_energy_at_exit(self):
        """Если последний заряд закончился на открытом выходе, игрок проиграл."""
        self.stand_on(4, 1)
        self.stand_on(6, 1)
        self.game.energy = 1
        self.game.level["energyDrain"] = 1
        self.game.x, self.game.y = self.game.exit
        self.game.update(1, 0, 0)
        self.assertEqual(self.game.state, "lost")
