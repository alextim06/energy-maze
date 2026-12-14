"""Виджет поля. Читает состояние игры и рисует его без изменения правил."""
from math import sin
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QPainter, QPen, QColor, QIcon
from PyQt6.QtWidgets import QWidget
from game import CELL, ROBOT_SIZE
from storage import ROOT


def picture(name, size):
    return QIcon(str(ROOT / "resources" / (name + ".svg"))).pixmap(size, size)


class Board(QWidget):
    def __init__(self):
        super().__init__()
        self.game = None
        self.robot = picture("robot", ROBOT_SIZE)
        self.crystal = picture("crystal", 24)
        self.setMinimumSize(320, 260)

    def paintEvent(self, event):
        g = self.game
        if not g:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        # Все координаты логики заданы в пикселях при клетке 40 × 40.
        scale = min(self.width() / g.width, self.height() / g.height)
        p.translate((self.width() - g.width * scale) / 2, (self.height() - g.height * scale) / 2)
        p.scale(scale, scale)

        def box(x, y, w, h, color, radius=4):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(color))
            p.drawRoundedRect(QRectF(x - w/2, y - h/2, w, h), radius, radius)

        box(g.width/2, g.height/2, g.width, g.height, "#1c2946", 10)
        for x in range(0, g.width, CELL):
            for y in range(0, g.height, CELL):
                box(x + 20, y + 20, 39, 39, "#131e36", 2)
        for x, y in g.walls:
            box(x, y, 39, 39, "#283866")
            box(x, y - 2, 38, 34, "#43588b")
            box(x, y - 17, 32, 2, "#647db2")

        # Дверь с замком или стрелкой.
        x, y = g.exit
        color = "#ff637e" if g.crystals else "#54f7ac"
        box(x, y, 36, 36, color, 7)
        box(x, y, 31, 31, "#1c2540", 5)
        if g.crystals:
            box(x, y - 3, 12, 14, color, 6)
            box(x, y - 3, 7, 9, "#1c2540", 4)
            box(x, y + 4, 17, 12, color, 2)
        else:
            p.setPen(QPen(QColor(color), 3))
            p.drawLine(int(x-9), int(y), int(x+9), int(y))
            for dy in (-7, 7):
                p.drawLine(int(x+2), int(y+dy), int(x+9), int(y))

        for x, y in g.crystals:
            box(x, y, 32, 32, "#163f52", 16)
            p.drawPixmap(round(x - self.crystal.deviceIndependentSize().width()/2), round(y - 12 + sin(g.time*4)*2), self.crystal)
        for (x, y), active in g.stations.items():
            color = "#72f58e" if active else "#54647d"
            box(x, y, 30, 30, color, 8)
            box(x, y, 26, 26, "#15353b" if active else "#19233b", 6)
            box(x, y, 16, 4, color)
            if active:
                box(x, y, 4, 16, color)

        for x, y, direction, offset in g.lasers:
            p.save()
            p.translate(x, y)
            if direction == "v":
                p.rotate(90)
            if g.laser_active(offset):
                box(0, 0, 40, 11, "#69522445")
                box(0, 0, 40, 5, "#ff3459")
                box(0, 0, 40, 2, "#ffb8bb")
            else:
                for i in range(-12, 13, 6):
                    box(i, 0, 2, 2, "#926078")
            for end in (-18, 18):
                box(end, 0, 4, 14, "#ff7189")
            p.restore()

        for trap in g.traps:
            p.setPen(QPen(QColor("#946a56"), 2, Qt.PenStyle.DotLine))
            p.drawLine(int(trap.start[0]), int(trap.start[1]), int(trap.end[0]), int(trap.end[1]))
            p.save()
            p.translate(trap.x, trap.y)
            p.rotate(g.time * 90)
            for i in range(4):
                box(0, 0, 27, 8, "#ff9960", 1)
                p.rotate(45)
            box(0, 0, 18, 18, "#743d42", 9)
            box(0, 0, 8, 8, "#ffe0a6")
            p.restore()

        if g.immune > 0 and int(g.immune * 10) % 2:
            p.setOpacity(0.5)
        box(g.x, g.y, 32, 32, "#48629b", 16)
        p.drawPixmap(round(g.x - self.robot.deviceIndependentSize().width()/2), round(g.y - self.robot.deviceIndependentSize().height()/2), self.robot)
        p.end()
