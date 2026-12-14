"""Виджет поля. Читает состояние игры и рисует его без изменения правил."""
from math import sin
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QPainter, QPen, QColor, QIcon, QFont
from PyQt6.QtWidgets import QWidget
from game import CELL, ROBOT_SIZE
from storage import ROOT


def picture(name, size):
    return QIcon(str(ROOT / "resources" / (name + ".svg"))).pixmap(size, size)


class MiniMap(QWidget):
    """Рисуем карточку из той же карты, которая загружается в игру."""
    def __init__(self, rows):
        super().__init__()
        self.rows = rows
        self.setFixedSize(126, 78)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event):
        p = QPainter(self)
        rows = self.rows
        p.fillRect(self.rect(), QColor("#0c1429"))
        if not self.isEnabled():
            p.setOpacity(0.65)
        size = min(self.width() / len(rows[0]), self.height() / len(rows))
        p.translate((self.width() - size*len(rows[0])) / 2, (self.height() - size*len(rows)) / 2)
        colors = {"#": "#526898", "P": "#ffffff", "C": "#48efd9", "B": "#87f694",
                  "E": "#ff7189", "L": "#ff4366", "T": "#ffa462"}
        for y, row in enumerate(rows):
            for x, symbol in enumerate(row):
                if symbol in colors:
                    p.fillRect(QRectF(x*size, y*size, size, size), QColor(colors[symbol]))
        p.end()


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
            warning = g.laser_warning(offset)
            if g.laser_active(offset):
                box(0, 0, 40, 11, "#69522445")
                box(0, 0, 40, 5, "#ff3459")
                box(0, 0, 40, 2, "#ffb8bb")
            elif warning:
                # Пульсирующий пунктир отличается от сплошного красного луча.
                for i in range(-12, 13, 8):
                    box(i, 0, 5, 4 + 2*sin(g.time*18), "#ffcf63")
            else:
                for i in range(-12, 13, 6):
                    box(i, 0, 2, 2, "#926078")
            for end in (-18, 18):
                box(end, 0, 4, 14, "#ffcf63" if warning else "#ff7189")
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
        p.setOpacity(1)
        for start, amount, x, y in g.effects:
            # Всплывающая надпись движется по игровому времени, пауза её замораживает.
            progress = (g.time - start) / 0.9
            color = QColor("#80ffac" if amount > 0 else "#ff8397")
            p.setOpacity(1 - progress ** 2)
            p.setPen(QPen(color, 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            radius = 16 + 17 * progress
            p.drawEllipse(QRectF(x - radius, y - radius, radius * 2, radius * 2))
            top = max(15, y - 34 - 23 * progress)
            box(x, top, 58, 24, "#0b132a", 9)
            p.setPen(color)
            p.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
            text = "+<1%" if 0 < amount < 1 else f"{amount:+.0f}%"
            p.drawText(QRectF(x - 29, top - 12, 58, 24), Qt.AlignmentFlag.AlignCenter, text)
        p.end()
