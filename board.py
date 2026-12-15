"""Игровое поле. Здесь только рисование, сами правила находятся в game.py."""
from PyQt6.QtCore import Qt, QRect
from PyQt6.QtGui import QPainter, QPen, QColor, QIcon
from PyQt6.QtWidgets import QWidget

from game import CELL, ROBOT_SIZE
from storage import ROOT


def picture(name, size):
    path = ROOT / "resources" / (name + ".svg")
    return QIcon(str(path)).pixmap(size, size)


class Board(QWidget):
    def __init__(self):
        super().__init__()
        self.game = None
        self.robot = picture("robot", ROBOT_SIZE)
        self.crystal = picture("crystal", 24)
        self.station = picture("station", 30)
        self.trap = picture("trap", 26)
        self.lock = picture("lock", 22)

    def paintEvent(self, event):
        if not self.game:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        # Вписываем весь лабиринт в окно с сохранением пропорций.
        width = self.game.width
        height = self.game.height
        scale = min(self.width() / width, self.height() / height)
        painter.translate((self.width() - width * scale) / 2,
                          (self.height() - height * scale) / 2)
        painter.scale(scale, scale)

        self.draw_walls(painter)
        self.draw_exit(painter)
        self.draw_items(painter)
        self.draw_lasers(painter)
        self.draw_traps(painter)
        self.draw_robot(painter)
        painter.end()

    def draw_walls(self, painter):
        painter.fillRect(0, 0, self.game.width, self.game.height, QColor("#172742"))
        for x, y in self.game.walls:
            left = int(x - CELL / 2)
            top = int(y - CELL / 2)
            painter.fillRect(left, top, CELL - 1, CELL - 1, QColor("#536e9d"))

    def draw_exit(self, painter):
        x, y = self.game.exit
        door = QRect(int(x) - 17, int(y) - 17, 34, 34)
        if self.game.crystals:
            painter.fillRect(door, QColor("#c33451"))
            painter.drawPixmap(int(x) - 11, int(y) - 11, self.lock)
        else:
            painter.fillRect(door, QColor("#45db99"))
            painter.setPen(QColor("#143453"))
            painter.drawText(door, Qt.AlignmentFlag.AlignCenter, "➜")

    def draw_items(self, painter):
        for x, y in self.game.crystals:
            painter.drawPixmap(int(x) - 12, int(y) - 12, self.crystal)
        for (x, y), active in self.game.stations.items():
            if not active:
                painter.setOpacity(0.25)
            painter.drawPixmap(int(x) - 15, int(y) - 15, self.station)
            painter.setOpacity(1)

    def draw_lasers(self, painter):
        for x, y, direction, offset in self.game.lasers:
            if self.game.laser_active(offset):
                pen = QPen(QColor("#ff4361"), 4)
            elif self.game.laser_warning(offset):
                pen = QPen(QColor("#ffcf56"), 3, Qt.PenStyle.DashLine)
            else:
                pen = QPen(QColor("#a3adc3"), 2, Qt.PenStyle.DotLine)
            painter.setPen(pen)
            half = CELL // 2
            x, y = int(x), int(y)
            if direction == "h":
                painter.drawLine(x - half, y, x + half, y)
            else:
                painter.drawLine(x, y - half, x, y + half)

    def draw_traps(self, painter):
        painter.setPen(QPen(QColor("#bb8464"), 2, Qt.PenStyle.DotLine))
        for trap in self.game.traps:
            x1, y1 = trap.start
            x2, y2 = trap.end
            painter.drawLine(int(x1), int(y1), int(x2), int(y2))
            painter.drawPixmap(round(trap.x) - 13, round(trap.y) - 13, self.trap)

    def draw_robot(self, painter):
        # Во время неуязвимости робот мигает.
        if self.game.immune > 0 and int(self.game.immune * 10) % 2:
            painter.setOpacity(0.4)
        left = round(self.game.x - ROBOT_SIZE / 2)
        top = round(self.game.y - ROBOT_SIZE / 2)
        painter.drawPixmap(left, top, self.robot)
