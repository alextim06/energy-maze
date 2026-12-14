"""Запуск приложения и переходы между экранами."""
import sys
import time
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer, QUrl, QEvent
from PyQt6.QtGui import QIcon, QPainter, QColor
from PyQt6.QtMultimedia import QSoundEffect, QMediaPlayer, QAudioOutput
from PyQt6.QtWidgets import QApplication, QMainWindow, QStackedWidget, QMessageBox, QFileDialog

import menu
import storage
from game import Game
from storage import ROOT

# При русской раскладке на клавишах WASD находятся буквы ЦФЫВ.
KEYS = {ord("Ц"): ord("W"), ord("Ф"): ord("A"), ord("Ы"): ord("S"), ord("В"): ord("D")}


DEFAULT_MUSIC = ROOT / "resources" / "music.wav"


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Энергетический лабиринт")
        self.setWindowIcon(QIcon(str(ROOT / "resources/robot.svg")))
        self.resize(1120, 660)
        self.setMinimumSize(940, 560)
        style = (ROOT / "style.qss").read_text(encoding="utf-8")
        self.setStyleSheet(style.replace("url(resources/", f"url({ROOT.as_posix()}/resources/"))
        self.levels, self.errors = storage.scan_levels()
        self.stats = storage.read_json(storage.STATS, {})
        self.volume = {"music": 20, "effects": 65}
        settings = storage.read_json(storage.SETTINGS, {})
        # У старых настроек ещё нет поля track. Сохраняем прежний выбор музыки.
        local_mp3 = ROOT / "resources" / "music.mp3"
        previous = str(local_mp3) if local_mp3.is_file() else ""
        track = settings.pop("track", previous)
        self.volume.update(settings)
        self.keys = set()
        self.game = None
        # Длинный трек воспроизводим отдельно от коротких звуков игры.
        self.music = QMediaPlayer(self)
        self.music_output = QAudioOutput(self)
        self.music.setAudioOutput(self.music_output)
        self.music.setLoops(QMediaPlayer.Loops.Infinite.value)

        self.sounds = {}
        for name in ["collect", "power", "hit", "win", "lost"]:
            sound = QSoundEffect(self)
            sound.setSource(QUrl.fromLocalFile(str(ROOT / "resources" / (name + ".wav"))))
            self.sounds[name] = sound
        self.apply_volume()

        self.pages = QStackedWidget()
        self.setCentralWidget(self.pages)
        self.main_page = menu.main_menu(self)
        self.play_page = menu.game_screen(self)
        self.pause_page = menu.pause_menu(self)
        self.settings_page = menu.settings(self, DEFAULT_MUSIC)
        for page in [self.main_page, self.play_page, self.pause_page, self.settings_page]:
            self.pages.addWidget(page)
        self.temporary = None
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)

        self.music.errorOccurred.connect(self.music_error)
        self.play_track(Path(track) if track else DEFAULT_MUSIC)

    def show_temporary(self, page):
        # Выбор уровня, статистика и итоги каждый раз строятся по свежим данным.
        if self.temporary:
            self.pages.removeWidget(self.temporary)
            self.temporary.deleteLater()
        self.temporary = page
        self.pages.addWidget(page)
        self.pages.setCurrentWidget(page)

    def home(self):
        self.timer.stop()
        self.keys.clear()
        self.game = self.board.game = None
        self.pages.setCurrentWidget(self.main_page)

    def show_levels(self):
        self.levels, self.errors = storage.scan_levels()
        self.show_temporary(menu.level_menu(self))
        if self.errors or not self.levels:
            message = "\n".join(self.errors) or "В папке levels нет уровней."
            QMessageBox.warning(self, "Не удалось загрузить уровни", message)

    def show_help(self):
        self.show_temporary(menu.help_screen(self))

    def show_stats(self):
        self.show_temporary(menu.statistics(self))

    def reset_stats(self):
        if menu.confirm(self, "Сбросить статистику?",
                        "Все рекорды будут удалены. Снова будет доступен только первый уровень. "
                        "Громкость музыки и звуков сохранится.", "Сбросить"):
            try:
                storage.save_json(storage.STATS, {})
            except OSError:
                QMessageBox.warning(self, "Ошибка", "Не удалось записать файл статистики.")
                return
            self.stats.clear()
            self.show_stats()

    def leave_level(self):
        if menu.confirm(self, "Выйти из уровня?",
                        "Текущая попытка прервётся. Рекорды сохранятся.", "Выйти"):
            self.home()

    def show_settings(self):
        self.previous = self.pages.currentWidget()
        self.pages.setCurrentWidget(self.settings_page)

    def select_track(self, index):
        path = Path(self.track_list.itemData(index))
        if path != self.track:
            self.play_track(path)
            self.save_settings()

    def choose_music(self):
        filename, _ = QFileDialog.getOpenFileName(
            self, "Выбрать музыку", str(self.track.parent), "Музыка (*.mp3 *.wav)"
        )
        if filename:
            self.play_track(Path(filename))
            self.save_settings()

    def reset_music(self):
        self.play_track(DEFAULT_MUSIC)
        self.save_settings()

    def play_track(self, path):
        missing = not path.is_file()
        self.track = DEFAULT_MUSIC if missing else path
        self.music.setSource(QUrl.fromLocalFile(str(self.track)))
        self.music.play()
        # Для файла из проводника создаём отдельный пункт, если его нет в списке.
        index = self.track_list.findData(str(self.track))
        if index < 0:
            self.track_list.addItem(self.track.stem, str(self.track))
            index = self.track_list.count() - 1
        self.track_list.setCurrentIndex(index)
        self.track_list.setToolTip(str(self.track))
        self.default_button.setEnabled(self.track != DEFAULT_MUSIC)
        self.track_notice.setText("Файл не найден. Включена стандартная музыка." if missing else "Выбранный трек повторяется по кругу.")

    def music_error(self, error, message):
        if self.track != DEFAULT_MUSIC:
            self.reset_music()
            self.track_notice.setText("Не удалось открыть трек. Включена стандартная музыка.")
        else:
            self.track_notice.setText("Не удалось воспроизвести стандартную музыку.")

    def save_settings(self):
        # Пустая строка означает явный выбор стандартной музыки.
        settings = self.volume.copy()
        settings["track"] = "" if self.track == DEFAULT_MUSIC else str(self.track)
        try:
            storage.save_json(storage.SETTINGS, settings)
        except OSError:
            QMessageBox.warning(self, "Настройки", "Не удалось сохранить настройки на диске.")

    def apply_volume(self):
        self.music_output.setVolume(self.volume["music"] / 100)
        for sound in self.sounds.values():
            sound.setVolume(self.volume["effects"] / 100)

    def set_volume(self, key, value, field):
        self.volume[key] = value
        field.setText(f"{value}%")
        self.apply_volume()

    def leave_settings(self):
        self.save_settings()
        self.pages.setCurrentWidget(self.previous)

    def closeEvent(self, event):
        if self.timer.isActive():
            self.pause()
        message = "Настройки и рекорды сохранятся."
        if self.game and self.game.state == "playing":
            message = "Текущая попытка прервётся. " + message
        if not menu.confirm(self, "Закрыть игру?", message, "Выйти"):
            event.ignore()
            return
        self.save_settings()
        self.timer.stop()
        event.accept()

    def start(self, index):
        self.index = index
        level = self.levels[index]
        self.game = Game(level)
        self.board.game = self.game
        self.level_title.setText("Уровень " + level["level"])
        self.update_panel()
        self.resume()

    def restart(self):
        name = self.game.level["level"]
        self.levels, self.errors = storage.scan_levels()
        for i, level in enumerate(self.levels):
            if level["level"] == name:
                self.start(i)
                return
        self.home()
        self.show_levels()

    def pause(self):
        self.timer.stop()
        self.keys.clear()
        # На паузе вместо работающего поля показываем его затемнённый снимок.
        snapshot = self.pages.grab()
        painter = QPainter(snapshot)
        painter.fillRect(snapshot.rect(), QColor(5, 10, 25, 167))
        painter.end()
        self.pause_page.setPixmap(snapshot)
        self.pages.setCurrentWidget(self.pause_page)

    def resume(self):
        self.keys.clear()
        self.pages.setCurrentWidget(self.play_page)
        self.last_time = time.perf_counter()
        self.timer.start(16)

    def changeEvent(self, event):
        if event.type() == QEvent.Type.ActivationChange and not self.isActiveWindow():
            if hasattr(self, "timer") and self.timer.isActive():
                self.pause()
        super().changeEvent(event)

    def keyPressEvent(self, event):
        if event.isAutoRepeat():
            return
        page = self.pages.currentWidget()
        if event.key() == Qt.Key.Key_Escape:
            if page == self.play_page:
                self.pause()
            elif page == self.pause_page:
                self.resume()
            elif page == self.settings_page:
                self.leave_settings()
            elif page == self.temporary:
                self.home()
        elif page == self.play_page:
            self.keys.add(KEYS.get(event.key(), event.key()))
        else:
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if not event.isAutoRepeat():
            self.keys.discard(KEYS.get(event.key(), event.key()))

    def tick(self):
        # QTimer только вызывает метод. Длительность кадра измеряем отдельно.
        now = time.perf_counter()
        dt = now - self.last_time
        self.last_time = now
        g = self.game
        hits = g.hits
        count = len(g.crystals)
        stations = sum(g.stations.values())
        dx = (ord("D") in self.keys) - (ord("A") in self.keys)
        dy = (ord("S") in self.keys) - (ord("W") in self.keys)
        # При задержке окна делим путь на короткие шаги, чтобы не перескочить стену.
        while dt > 0 and g.state == "playing":
            step = min(dt, 1/60)
            g.update(step, dx, dy)
            dt -= step
        if g.hits > hits:
            self.sounds["hit"].play()
        if len(g.crystals) < count:
            self.sounds["collect"].play()
        if sum(g.stations.values()) < stations:
            self.sounds["power"].play()
        self.update_panel()
        self.board.update()
        if g.state != "playing":
            self.timer.stop()
            if g.state == "won":
                storage.record(self.stats, g)
                self.sounds["win"].play()
            else:
                self.sounds["lost"].play()
            self.show_temporary(menu.result(self))

    def update_panel(self):
        g = self.game
        percent = round(g.energy)
        if g.energy > 0 and percent == 0:
            percent = 1
        color = "#62edaa" if g.energy > 50 else "#ffd260" if g.energy >= 20 else "#ff637e"
        if self.bar.value() != percent or self.bar.property("color") != color:
            self.bar.setProperty("color", color)
            self.energy.setText(f"{percent}%")
            self.bar.setValue(percent)
            self.bar.setStyleSheet("QProgressBar::chunk {background: " + color + "; border-radius: 5px;}")
        self.clock.setText(menu.format_time(g.time))
        self.collected.setText(f"{g.total - len(g.crystals)} / {g.total}")
        if not g.crystals:
            self.hint.setText("Выход открыт!")
        elif self.index == 0:
            self.hint.setText("W A S D  •  Ход\nEsc  •  Пауза")
        elif self.index == 1:
            self.hint.setText("Зелёный плюс\nдаёт до 30% заряда")
        else:
            self.hint.setText("Не касайся лучей\nи ловушек")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = Window()
    window.show()
    sys.exit(app.exec())
