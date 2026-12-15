"""Правила одной попытки. Этот файл не зависит от интерфейса PyQt."""
from math import hypot

CELL = 40
ROBOT_SIZE = 24
SPEED = 120
TRAP_SPEED = 80
LASER_DAMAGE = 15
TRAP_DAMAGE = 20
CHARGE = 30
IMMUNITY = 1.0


def center(col, row):
    """Переводим номер клетки в координаты её центра в пикселях."""
    return (col + 0.5) * CELL, (row + 0.5) * CELL


class Trap:
    def __init__(self, data):
        self.start = center(*data["start"])
        self.end = center(*data["end"])
        self.x, self.y = self.start

    def move(self, dt):
        dx = self.end[0] - self.x
        dy = self.end[1] - self.y
        distance = hypot(dx, dy)
        step = TRAP_SPEED * dt
        if distance <= step:
            self.x, self.y = self.end
            self.start, self.end = self.end, self.start
        else:
            self.x += dx / distance * step
            self.y += dy / distance * step


class Game:
    def __init__(self, level):
        self.level = level
        self.energy = level["initialEnergy"]
        self.time = 0.0
        self.hits = 0
        self.immune = 0
        self.state = "playing"
        self.walls = []
        self.crystals = []
        self.stations = {}
        self.traps = []
        for route in level["traps"]:
            self.traps.append(Trap(route))
        self.lasers = []
        for laser in level["lasers"]:
            x, y = center(*laser["position"])
            self.lasers.append((x, y, laser["direction"], laser.get("offset", 0)))

        self.read_map(level["map"])

    def read_map(self, rows):
        self.width = len(rows[0]) * CELL
        self.height = len(rows) * CELL
        for row, line in enumerate(rows):
            for col, symbol in enumerate(line):
                point = center(col, row)
                if symbol == "#":
                    self.walls.append(point)
                elif symbol == "P":
                    self.x, self.y = point
                elif symbol == "C":
                    self.crystals.append(point)
                elif symbol == "B":
                    self.stations[point] = True
                elif symbol == "E":
                    self.exit = point
        self.total = len(self.crystals)

    def blocked(self, x, y):
        half = ROBOT_SIZE / 2
        if x < half or x > self.width - half:
            return True
        if y < half or y > self.height - half:
            return True
        # До последнего кристалла дверь считается стеной.
        obstacles = self.walls
        if self.crystals:
            obstacles = self.walls + [self.exit]
        limit = half + CELL / 2
        for wall_x, wall_y in obstacles:
            if abs(x - wall_x) < limit and abs(y - wall_y) < limit:
                return True
        return False

    def touching(self, x, y, width, height):
        """Пересекаются ли прямоугольники робота и объекта?"""
        overlap_x = abs(self.x - x) < (ROBOT_SIZE + width) / 2
        overlap_y = abs(self.y - y) < (ROBOT_SIZE + height) / 2
        return overlap_x and overlap_y

    def damage(self, amount):
        if self.immune > 0:
            return
        self.energy -= amount
        self.hits += 1
        self.immune = IMMUNITY

    def laser_active(self, offset):
        # Две секунды луч включён, ещё две выключен.
        return (self.time + offset) % 4 < 2

    def laser_warning(self, offset):
        # Последние 0,7 секунды перед включением луча ещё безопасны.
        return (self.time + offset) % 4 >= 3.3

    def move_player(self, dt, dx, dy):
        if dx == 0 and dy == 0:
            return
        # При движении по диагонали длина направления равна корню из двух.
        step = SPEED * dt / hypot(dx, dy)
        next_x = self.x + dx * step
        next_y = self.y + dy * step

        # Проверяем оси отдельно, чтобы можно было скользить вдоль стены.
        if not self.blocked(next_x, self.y):
            self.x = next_x
        if not self.blocked(self.x, next_y):
            self.y = next_y

    def check_traps(self, dt):
        for trap in self.traps:
            trap.move(dt)
            if self.touching(trap.x, trap.y, 26, 26):
                self.damage(TRAP_DAMAGE)

    def check_lasers(self):
        for x, y, direction, offset in self.lasers:
            if not self.laser_active(offset):
                continue
            if direction == "h":
                width, height = CELL, 4
            else:
                width, height = 4, CELL
            if self.touching(x, y, width, height):
                self.damage(LASER_DAMAGE)

    def collect_crystals(self):
        # Идём по копии списка, потому что из исходного удаляем кристаллы.
        for x, y in self.crystals.copy():
            if self.touching(x, y, 18, 22):
                self.crystals.remove((x, y))

    def use_stations(self):
        for (x, y), active in self.stations.items():
            if active and self.energy < 100 and self.touching(x, y, 28, 28):
                self.energy = min(100, self.energy + CHARGE)
                self.stations[(x, y)] = False

    def update(self, dt, dx, dy):
        """Один шаг игры. dt — время в секундах, dx и dy — направления."""
        if self.state != "playing":
            return

        self.time += dt
        self.immune = max(0, self.immune - dt)
        self.energy -= self.level["energyDrain"] * dt

        self.move_player(dt, dx, dy)
        self.check_traps(dt)
        self.check_lasers()

        # С нулевым зарядом уже нельзя ни зарядиться, ни победить.
        if self.energy <= 0:
            self.energy = 0
            self.state = "lost"
            return

        self.collect_crystals()
        self.use_stations()
        exit_x, exit_y = self.exit
        if not self.crystals and self.touching(exit_x, exit_y, CELL, CELL):
            self.state = "won"
