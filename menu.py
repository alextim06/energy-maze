"""Экраны игры. Каждая функция создаёт свою страницу из виджетов Qt."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QProgressBar, QGridLayout, QSlider,
                             QScrollArea, QDialog, QComboBox, QButtonGroup, QFormLayout)

from board import Board, picture
from storage import ROOT

CENTER = Qt.AlignmentFlag.AlignCenter


def label(text, style=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(style)
    return widget


def button(text, action, style=""):
    widget = QPushButton(text)
    widget.setObjectName(style)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    widget.clicked.connect(action)
    return widget


def image(name, size):
    icon = QLabel()
    icon.setPixmap(picture(name, size))
    icon.setAlignment(CENTER)
    return icon


def centered(title, width):
    """Общая белая панель для меню, паузы, настроек и результатов."""
    page = QWidget()
    outer = QVBoxLayout(page)
    frame = QFrame()
    frame.setObjectName("panel")
    frame.setFixedWidth(width)
    outer.addWidget(frame, alignment=CENTER)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(30, 26, 30, 26)
    layout.setSpacing(12)
    header = label(title, "title")
    header.setAlignment(CENTER)
    layout.addWidget(header)
    return page, layout


def main_menu(win):
    page, layout = centered("Энергетический лабиринт", 540)
    layout.insertWidget(0, image("robot", 100))
    goal = label("Собери все кристаллы и доберись до выхода.", "muted")
    goal.setAlignment(CENTER)
    layout.addWidget(goal)
    layout.addSpacing(10)
    layout.addWidget(button("Играть", win.show_levels, "primary"))
    layout.addWidget(button("Как играть", win.show_help))
    row = QHBoxLayout()
    row.addWidget(button("Статистика", win.show_stats))
    row.addWidget(button("Настройки", win.show_settings))
    layout.addLayout(row)
    layout.addWidget(button("Выход", win.close, "quiet"))
    return page


def help_screen(win):
    page, layout = centered("Как играть", 790)
    layout.addWidget(label("Собери все кристаллы и доберись до выхода, пока есть энергия.", "muted"))
    objects = [
        ("robot", "Робот", "W A S D — движение. Esc — пауза и продолжение игры."),
        ("bolt", "Энергия", "Заряд убывает даже на месте. При 0% попытка закончится."),
        ("crystal", "Кристалл", "Собери все кристаллы. Выход станет зелёным и откроется."),
        ("station", "Станция", "Восстанавливает до 30% заряда один раз за попытку."),
        ("laser", "Лазер", "Красный луч отнимает 15%. За 0,7 секунды до включения\nпоявляется жёлтый пунктир. По нему ещё можно пройти."),
        ("trap", "Ловушка", "Движется по пунктиру. При касании отнимает 20% заряда.")
    ]
    grid = QGridLayout()
    grid.setColumnStretch(2, 1)
    grid.setHorizontalSpacing(24)
    grid.setVerticalSpacing(12)
    for i, (icon, name, text) in enumerate(objects):
        grid.addWidget(image(icon, 32), i, 0)
        grid.addWidget(label(name), i, 1)
        grid.addWidget(label(text, "muted"), i, 2)
    layout.addLayout(grid)
    layout.addSpacing(6)
    layout.addWidget(button("Главное меню", win.home))
    return page


def confirm(win, title, message, action):
    """Только явный выбор действия подтверждает выход или сброс."""
    dialog = QDialog(win)
    dialog.setWindowTitle(title)
    dialog.setFixedWidth(460)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(26, 22, 26, 22)
    layout.setSpacing(18)
    layout.addWidget(label(title, "value"))
    info = label(message, "muted")
    info.setWordWrap(True)
    layout.addWidget(info)
    row = QHBoxLayout()
    cancel = button("Отмена", dialog.reject)
    cancel.setDefault(True)
    row.addWidget(cancel)
    row.addWidget(button(action, dialog.accept, "danger"))
    layout.addLayout(row)
    cancel.setFocus()
    accepted = dialog.exec() == QDialog.DialogCode.Accepted
    dialog.deleteLater()
    return accepted


def level_menu(win):
    page, layout = centered("Выбор уровня", 540)
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFixedHeight(284)
    items = QWidget()
    column = QVBoxLayout(items)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(10)

    # У каждой кнопки есть номер. Группа передаёт этот номер в метод start.
    group = QButtonGroup(page)
    group.idClicked.connect(win.start)
    for index, level in enumerate(win.levels):
        name = level["level"]
        if name in win.stats:
            status = "Пройден"
        elif index == 0 or win.levels[index - 1]["level"] in win.stats:
            status = "Доступен"
        else:
            status = "Закрыт"

        choice = QPushButton(f"Уровень {name}     ·     {status}")
        choice.setAccessibleName(f"Уровень {name}. {status}")
        if status == "Закрыт":
            choice.setText("🔒  " + choice.text())
            choice.setEnabled(False)
        elif status == "Доступен":
            choice.setObjectName("primary")
        group.addButton(choice, index)
        column.addWidget(choice)

    column.addStretch()
    area.setWidget(items)
    layout.addWidget(area)
    layout.addWidget(button("Главное меню", win.home, "quiet"))
    return page


def game_screen(win):
    page = QWidget()
    row = QHBoxLayout(page)
    row.setContentsMargins(24, 20, 24, 20)
    row.setSpacing(20)
    win.board = Board()
    row.addWidget(win.board, 1)

    panel = QFrame()
    panel.setObjectName("panel")
    panel.setFixedSize(220, 510)
    side = QVBoxLayout(panel)
    side.setContentsMargins(20, 22, 20, 22)
    side.setSpacing(10)
    win.level_title = label("", "value")
    win.level_title.setWordWrap(True)
    win.energy = label("", "value")
    win.bar = QProgressBar()
    win.bar.setTextVisible(False)
    win.bar.setFixedHeight(12)
    win.collected = label("", "value")
    win.clock = label("", "value")
    win.hint = label("", "muted")
    win.hint.setWordWrap(True)
    pause = button("Пауза", win.pause, "primary")
    pause.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    side.addWidget(win.level_title)
    side.addStretch()
    side.addWidget(label("Энергия", "muted"))
    side.addWidget(win.energy)
    side.addWidget(win.bar)
    side.addStretch()
    side.addWidget(label("Кристаллы", "muted"))
    side.addWidget(win.collected)
    side.addStretch()
    side.addWidget(label("Время", "muted"))
    side.addWidget(win.clock)
    side.addStretch()
    side.addWidget(win.hint)
    side.addWidget(pause)
    row.addWidget(panel)
    return page


def pause_menu(win):
    page, layout = centered("Пауза", 420)
    layout.addWidget(button("Продолжить", win.resume, "primary"))
    layout.addWidget(button("Перезапустить уровень", win.restart))
    layout.addWidget(button("Настройки", win.show_settings))
    layout.addWidget(button("Главное меню", win.leave_level, "quiet"))
    return page


def volume_slider(layout, title, value):
    row = QHBoxLayout()
    row.addWidget(label(title))
    row.addStretch()
    percent = label(f"{value}%", "accent")
    row.addWidget(percent)
    layout.addLayout(row)
    slider = QSlider(Qt.Orientation.Horizontal)
    slider.setRange(0, 100)
    slider.setValue(value)
    layout.addWidget(slider)
    return slider, percent


def settings(win, default_music):
    page, layout = centered("Настройки", 590)
    layout.setSpacing(10)
    layout.addWidget(label("Фоновая музыка", "small"))
    win.track_list = QComboBox()
    win.track_list.setAccessibleName("Текущий трек")
    win.track_list.setMaxVisibleItems(8)
    win.track_list.addItem("Стандартная музыка", str(default_music))
    for path in sorted((ROOT / "resources" / "music").glob("*")):
        if path.is_file() and path.suffix.lower() in (".mp3", ".wav"):
            win.track_list.addItem(path.stem, str(path))
    # activated срабатывает при выборе пользователем, но не при загрузке настроек.
    win.track_list.activated.connect(win.select_track)
    layout.addWidget(win.track_list)
    actions = QHBoxLayout()
    actions.addWidget(button("Открыть файл…", win.choose_music))
    win.default_button = button("Вернуть стандартную", win.reset_music)
    actions.addWidget(win.default_button)
    layout.addLayout(actions)
    win.track_notice = label("", "muted")
    win.track_notice.setWordWrap(True)
    layout.addWidget(win.track_notice)
    win.music_slider, win.music_percent = volume_slider(layout, "Музыка", win.volume["music"])
    win.effects_slider, win.effects_percent = volume_slider(layout, "Звуки", win.volume["effects"])
    win.music_slider.valueChanged.connect(win.change_volume)
    win.effects_slider.valueChanged.connect(win.change_volume)
    win.effects_slider.sliderReleased.connect(win.sounds["collect"].play)
    layout.addWidget(button("Назад", win.leave_settings))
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
    row = QHBoxLayout()
    row.addWidget(button("Главное меню", win.home))
    reset = button("Сбросить статистику", win.reset_stats, "danger")
    reset.setEnabled(bool(win.stats))
    row.addWidget(reset)
    layout.addLayout(row)
    return page


def format_time(seconds, precise=False):
    hundredths = round(seconds * 100)
    text = f"{hundredths // 6000:02}:{hundredths // 100 % 60:02}"
    if precise:
        text += f",{hundredths % 100:02}"
    return text


def result(win):
    game = win.game
    last = win.index == len(win.levels) - 1
    if game.state == "lost":
        title = "Поражение"
    elif last:
        title = "Победа!"
    else:
        title = "Уровень пройден"

    page, layout = centered(title, 440)
    layout.addWidget(label("Уровень " + game.level["level"], "accent"))
    summary = QFormLayout()
    summary.setHorizontalSpacing(40)
    summary.addRow("Время", label(format_time(game.time, True)))
    summary.addRow("Кристаллы", label(f"{game.total - len(game.crystals)} из {game.total}"))
    summary.addRow("Попадания", label(str(game.hits)))
    if game.state == "won":
        summary.addRow("Остаток энергии", label(f"{game.energy:.2f}%"))
    else:
        summary.addRow(label("Энергия закончилась", "danger"))
    layout.addLayout(summary)

    layout.addSpacing(8)
    if game.state == "lost":
        layout.addWidget(button("Попробовать снова", win.restart, "primary"))
    elif last:
        layout.addWidget(button("Играть заново", win.play_again, "primary"))
    else:
        layout.addWidget(button("Следующий уровень", win.next_level, "primary"))
        layout.addWidget(button("Пройти заново", win.restart))
    layout.addWidget(button("Главное меню", win.home, "quiet"))
    return page
