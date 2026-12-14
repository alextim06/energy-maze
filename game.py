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
        self.effects = []  # Время события, изменение заряда и место на карте
        self.state = "playing"
        self.walls = []
        self.crystals = []
        self.stations = {}
        self.traps = [Trap(t) for t in level["traps"]]
        self.lasers = []
        for laser in level["lasers"]:
            x, y = center(*laser["position"])
            self.lasers.append((x, y, laser["direction"], laser.get("offset", 0)))

        for row, line in enumerate(level["map"]):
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
        self.width = len(level["map"][0]) * CELL
        self.height = len(level["map"]) * CELL

    def blocked(self, x, y):
        half = ROBOT_SIZE / 2
        if not (half <= x <= self.width - half and half <= y <= self.height - half):
            return True
        # До последнего кристалла дверь считается стеной.
        obstacles = self.walls
        if self.crystals:
            obstacles = self.walls + [self.exit]
        for wx, wy in obstacles:
            if abs(x - wx) < half + CELL / 2 and abs(y - wy) < half + CELL / 2:
                return True
        return False

    def touching(self, x, y, w, h):
        return (abs(self.x - x) < (ROBOT_SIZE + w) / 2 and
                abs(self.y - y) < (ROBOT_SIZE + h) / 2)

    def damage(self, amount):
        if self.immune <= 0:
            self.energy -= amount
            self.effects.append((self.time, -amount, self.x, self.y))
            self.hits += 1
            self.immune = IMMUNITY

    def laser_active(self, offset):
        # Две секунды луч включён, ещё две выключен.
        return (self.time + offset) % 4 < 2

    def laser_warning(self, offset):
        # Последние 0,7 секунды перед включением луча ещё безопасны.
        return (self.time + offset) % 4 >= 3.3

    def update(self, dt, dx, dy):
        """dt — секунды с прошлого обновления, dx и dy — направления от -1 до 1."""
        if self.state != "playing":
            return
        self.time += dt
        while self.effects and self.time - self.effects[0][0] >= 0.9:
            self.effects.pop(0)
        self.immune = max(0, self.immune - dt)
        self.energy -= self.level["energyDrain"] * dt

        # Делим на длину вектора, чтобы по диагонали робот не ускорялся.
        length = hypot(dx, dy)
        if length:
            step = SPEED * dt / length
            if not self.blocked(self.x + dx * step, self.y):
                self.x += dx * step
            if not self.blocked(self.x, self.y + dy * step):
                self.y += dy * step

        for trap in self.traps:
            trap.move(dt)
            if self.touching(trap.x, trap.y, 26, 26):
                self.damage(TRAP_DAMAGE)
        for x, y, direction, offset in self.lasers:
            if self.laser_active(offset):
                w, h = (CELL, 4) if direction == "h" else (4, CELL)
                if self.touching(x, y, w, h):
                    self.damage(LASER_DAMAGE)

        if self.energy <= 0:
            self.energy = 0
            self.state = "lost"
            return

        for point in self.crystals.copy():
            if self.touching(*point, 18, 22):
                self.crystals.remove(point)
        for point, active in self.stations.items():
            if active and self.energy < 100 and self.touching(*point, 28, 28):
                added = min(100 - self.energy, CHARGE)
                self.energy += added
                self.effects.append((self.time, added, self.x, self.y))
                self.stations[point] = False

        if not self.crystals and self.touching(*self.exit, CELL, CELL):
            self.state = "won"
