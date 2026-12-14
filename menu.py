"""Создание экранов из стандартных виджетов Qt."""
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QProgressBar, QGridLayout, QSlider, QScrollArea)
from board import Board, picture
from storage import ROOT

CENTER = Qt.AlignmentFlag.AlignCenter


def label(text, style=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(style)
    return widget


def button(text, action, icon="", style=""):
    b = QPushButton(text)
    b.setObjectName(style)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if icon:
        b.setIcon(QIcon(str(ROOT / "resources" / (icon + ".svg"))))
        b.setIconSize(QSize(21, 21))
        b.setText("  " + text)
    b.clicked.connect(action)
    return b


def panel():
    frame = QFrame()
    frame.setObjectName("panel")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(26, 24, 26, 24)
    layout.setSpacing(14)
    return frame, layout


def centered(title, width):
    page = QWidget()
    outer = QVBoxLayout(page)
    frame, layout = panel()
    frame.setFixedWidth(width)
    outer.addWidget(frame, alignment=CENTER)
    layout.addWidget(label(title, "title"))
    layout.addSpacing(6)
    return page, layout


def main_menu(win):
    page = QWidget()
    row = QHBoxLayout(page)
    row.setContentsMargins(64, 30, 30, 30)
    left = QVBoxLayout()
    left.setSpacing(12)
    left.addStretch()
    left.addWidget(label("Энергетический", "hero"))
    second = label("лабиринт", "hero")
    second.setStyleSheet("color: #62f2cf; margin-top: -14px;")
    left.addWidget(second)
    left.addSpacing(4)
    left.addWidget(label("Собери кристаллы и доберись до выхода,\nпока у робота не закончилась энергия.", "muted"))
    left.addSpacing(22)
    left.addWidget(button("Играть", win.show_levels, "play", "primary"))
    pair = QHBoxLayout()
    pair.addWidget(button("Статистика", win.show_stats, "stats"))
    pair.addWidget(button("Настройки", win.show_settings, "settings"))
    left.addLayout(pair)
    left.addWidget(button("Выход", win.close, "exit", "quiet"))
    left.addStretch()
    row.addLayout(left)
    art = QLabel()
    art.setAlignment(CENTER)
    art.setPixmap(picture("hero", 550))
    art.setMinimumSize(0, 0)
    row.addWidget(art, 1)
    return page


def level_menu(win):
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(60, 40, 60, 40)
    layout.setSpacing(22)
    layout.addStretch()
    layout.addWidget(label("Выбор уровня", "title"))
    count = sum(item["level"] in win.stats for item in win.levels)
    layout.addWidget(label(f"Пройдено  {count} из {len(win.levels)}", "accent"))
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFixedHeight(158)
    items = QWidget()
    grid = QGridLayout(items)
    grid.setSpacing(14)
    grid.setContentsMargins(0, 4, 12, 4)
    for i, level in enumerate(win.levels):
        name = level["level"]
        done = name in win.stats
        unlocked = i == 0 or win.levels[i-1]["level"] in win.stats
        status = "Пройден" if done else "Доступен" if unlocked else "Закрыт"
        icon = "check" if done else "bolt" if unlocked else "lock"
        b = button(f"{name}\n{status}", lambda checked, n=i: win.start(n),
                   icon, "done" if done else "level")
        b.setEnabled(unlocked)
        b.setMinimumWidth(146)
        grid.addWidget(b, i // 5, i % 5)
    area.setWidget(items)
    layout.addWidget(area)
    layout.addWidget(label("W A S D    Движение        Esc    Пауза", "muted"))
    layout.addSpacing(12)
    layout.addWidget(button("Главное меню", win.home, "back"), alignment=Qt.AlignmentFlag.AlignLeft)
    layout.addStretch()
    return page


def game_screen(win):
    page = QWidget()
    row = QHBoxLayout(page)
    row.setContentsMargins(24, 22, 24, 22)
    row.setSpacing(20)
    win.board = Board()
    row.addWidget(win.board, 1)
    frame, side = panel()
    frame.setFixedWidth(216)
    frame.setFixedHeight(510)
    win.level_title = label("", "subtitle")
    win.level_title.setWordWrap(True)
    side.addWidget(win.level_title)
    side.addSpacing(4)
    side.addWidget(label("ЭНЕРГИЯ", "small"))
    win.energy = label("", "value")
    side.addWidget(win.energy)
    win.bar = QProgressBar()
    win.bar.setTextVisible(False)
    win.bar.setFixedHeight(10)
    side.addWidget(win.bar)
    side.addSpacing(6)
    side.addWidget(label("КРИСТАЛЛЫ", "small"))
    win.collected = label("", "value")
    win.collected.setStyleSheet("color: #62f2cf;")
    side.addWidget(win.collected)
    side.addWidget(label("ВРЕМЯ", "small"))
    win.clock = label("", "value")
    side.addWidget(win.clock)
    side.addStretch()
    win.hint = label("", "muted")
    win.hint.setWordWrap(True)
    side.addWidget(win.hint)
    pause = button("Пауза", win.pause, "pause")
    pause.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    side.addWidget(pause)
    row.addWidget(frame)
    return page


def pause_menu(win):
    page, layout = centered("Пауза", 440)
    layout.addWidget(label("W A S D    Движение      Esc    Продолжить", "muted"))
    layout.addWidget(label("Лазеры включаются на 2 секунды.\nЗелёный плюс даёт до 30% заряда\nодин раз за попытку.", "muted"))
    layout.addWidget(button("Продолжить", win.resume, "play", "primary"))
    layout.addWidget(button("Перезапустить уровень", win.restart, "retry"))
    layout.addWidget(button("Настройки", win.show_settings, "settings"))
    layout.addWidget(button("Главное меню", win.home, "home", "quiet"))
    return page


def settings(win):
    page, layout = centered("Настройки", 500)
    for key, title in [("music", "Фоновая музыка"), ("effects", "Звуковые эффекты")]:
        line = QHBoxLayout()
        line.addWidget(label(title))
        line.addStretch()
        value = label(str(win.volume[key]) + "%", "accent")
        line.addWidget(value)
        layout.addLayout(line)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, 100)
        slider.setValue(win.volume[key])
        slider.valueChanged.connect(lambda v, k=key, field=value: win.set_volume(k, v, field))
        if key == "effects":
            slider.sliderReleased.connect(lambda: win.sounds["collect"].play())
        layout.addWidget(slider)
        layout.addSpacing(14)
    layout.addWidget(button("Назад", win.leave_settings, "back"))
    return page


def statistics(win):
    page, layout = centered("Статистика", 760)
    layout.addWidget(label("Энергия и урон указаны для попытки с лучшим временем.", "muted"))
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFixedHeight(260)
    table = QWidget()
    grid = QGridLayout(table)
    grid.setSpacing(14)
    for i, title in enumerate(["Уровень", "Лучшее время", "Энергия", "Попадания"]):
        grid.addWidget(label(title, "accent"), 0, i)
    for row, item in enumerate(win.levels, 1):
        name = item["level"]
        grid.addWidget(label(name), row, 0)
        record = win.stats.get(name)
        if record:
            grid.addWidget(label(format_time(record["time"], True)), row, 1)
            grid.addWidget(label(f'{record["energy"]:g}%'), row, 2)
            grid.addWidget(label(str(record["hits"])), row, 3)
        else:
            grid.addWidget(label("Не пройден", "muted"), row, 1)
    area.setWidget(table)
    layout.addWidget(area)
    layout.addWidget(button("Главное меню", win.home, "back"))
    return page


def format_time(seconds, precise=False):
    hundredths = round(seconds * 100)
    text = f"{hundredths // 6000:02}:{hundredths // 100 % 60:02}"
    if precise:
        text += f",{hundredths % 100:02}"
    return text


def result(win):
    g = win.game
    won = g.state == "won"
    last = win.index == len(win.levels) - 1
    title = "Победа!" if last else "Уровень пройден"
    page, layout = centered(title if won else "Поражение", 486)
    info = label("Уровень " + g.level["level"], "accent")
    if not won:
        info.setText(info.text() + "   /   Энергия закончилась")
        info.setStyleSheet("color: #ff8196;")
    layout.addWidget(info)
    values = [("Время", format_time(g.time, True)),
              ("Кристаллы", f"{g.total - len(g.crystals)} / {g.total}"),
              ("Попадания", str(g.hits))]
    if won:
        values.append(("Остаток энергии", f"{g.energy:.2f}%"))
    for name, value in values:
        row = QHBoxLayout()
        row.addWidget(label(name, "muted"))
        row.addStretch()
        row.addWidget(label(value))
        layout.addLayout(row)
    layout.addSpacing(6)
    if won:
        if last:
            layout.addWidget(button("Играть заново", lambda: win.start(0), "play", "primary"))
        else:
            layout.addWidget(button("Следующий уровень", lambda: win.start(win.index + 1), "next", "primary"))
            layout.addWidget(button("Пройти заново", win.restart, "retry"))
    else:
        layout.addWidget(button("Попробовать снова", win.restart, "play", "primary"))
    layout.addWidget(button("Главное меню", win.home, "home", "quiet"))
    return page
