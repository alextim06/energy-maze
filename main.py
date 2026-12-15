"""Запуск приложения и переходы между экранами."""
import sys
import time
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer, QUrl, QEvent
from PyQt6.QtGui import QIcon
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
        self.setStyleSheet((ROOT / "style.qss").read_text(encoding="utf-8"))
        self.levels, self.errors = storage.scan_levels()
        self.stats = storage.read_json(storage.STATS, {})
        settings = storage.read_json(storage.SETTINGS, {})
        self.volume = {"music": settings.get("music", 20), "effects": settings.get("effects", 65)}
        self.keys = set()
        self.game = None
        self.setup_audio()
        self.setup_pages()

        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)

        track = settings.get("track", "")
        if track:
            self.play_track(Path(track))
        else:
            self.play_track(DEFAULT_MUSIC)

    def setup_audio(self):
        self.music = QMediaPlayer(self)
        self.music_output = QAudioOutput(self)
        self.music.setAudioOutput(self.music_output)
        self.music.setLoops(QMediaPlayer.Loops.Infinite.value)
        self.music.errorOccurred.connect(self.music_error)

        self.sounds = {}
        for name in ["collect", "power", "hit", "win", "lost"]:
            sound = QSoundEffect(self)
            sound.setSource(QUrl.fromLocalFile(str(ROOT / "resources" / (name + ".wav"))))
            self.sounds[name] = sound
        self.apply_volume()

    def setup_pages(self):
        self.pages = QStackedWidget()
        self.setCentralWidget(self.pages)
        self.main_page = menu.main_menu(self)
        self.play_page = menu.game_screen(self)
        self.pause_page = menu.pause_menu(self)
        self.settings_page = menu.settings(self, DEFAULT_MUSIC)
        for page in [self.main_page, self.play_page, self.pause_page, self.settings_page]:
            self.pages.addWidget(page)
        self.temporary = None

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
        self.game = None
        self.board.game = None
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
        self.track = path
        if missing:
            self.track = DEFAULT_MUSIC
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
        if missing:
            self.track_notice.setText("Файл не найден. Включена стандартная музыка.")
        else:
            self.track_notice.setText("Выбранный трек повторяется по кругу.")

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

    def change_volume(self):
        self.volume["music"] = self.music_slider.value()
        self.volume["effects"] = self.effects_slider.value()
        self.music_percent.setText(f'{self.volume["music"]}%')
        self.effects_percent.setText(f'{self.volume["effects"]}%')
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
        self.music.stop()
        self.music.setSource(QUrl())
        for sound in self.sounds.values():
            sound.stop()
        event.accept()

    def start(self, index):
        self.index = index
        level = self.levels[index]
        self.game = Game(level)
        self.board.game = self.game
        self.level_title.setText("Уровень " + level["level"])
        self.update_panel()
        self.resume()

    def next_level(self):
        self.start(self.index + 1)

    def play_again(self):
        self.start(0)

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

    def direction(self):
        dx = 0
        dy = 0
        if Qt.Key.Key_W in self.keys:
            dy -= 1
        if Qt.Key.Key_S in self.keys:
            dy += 1
        if Qt.Key.Key_A in self.keys:
            dx -= 1
        if Qt.Key.Key_D in self.keys:
            dx += 1
        return dx, dy

    def tick(self):
        """Таймер вызывает этот метод примерно 60 раз в секунду."""
        now = time.perf_counter()
        elapsed = now - self.last_time
        self.last_time = now
        dx, dy = self.direction()
        game = self.game

        old_hits = game.hits
        old_crystals = len(game.crystals)
        old_stations = sum(game.stations.values())

        # При задержке окна делим путь на шаги, чтобы не перескочить стену.
        while elapsed > 0 and game.state == "playing":
            step = min(elapsed, 1 / 60)
            game.update(step, dx, dy)
            elapsed -= step

        if game.hits > old_hits:
            self.sounds["hit"].play()
        if len(game.crystals) < old_crystals:
            self.sounds["collect"].play()
        if sum(game.stations.values()) < old_stations:
            self.sounds["power"].play()

        self.update_panel()
        self.board.update()
        if game.state != "playing":
            self.finish_level()

    def finish_level(self):
        self.timer.stop()
        if self.game.state == "won":
            self.sounds["win"].play()
            try:
                storage.record(self.stats, self.game)
            except OSError:
                QMessageBox.warning(self, "Статистика", "Не удалось записать рекорд на диск.")
        else:
            self.sounds["lost"].play()
        self.show_temporary(menu.result(self))

    def update_panel(self):
        game = self.game
        percent = round(game.energy)
        if game.energy > 0 and percent == 0:
            percent = 1

        if game.energy > 50:
            color = "#11936a"
        elif game.energy >= 20:
            color = "#ecb42b"
        else:
            color = "#db4056"

        self.energy.setText(f"{percent}%")
        self.bar.setValue(percent)
        style = "QProgressBar::chunk {background: " + color + ";}"
        if self.bar.styleSheet() != style:
            self.bar.setStyleSheet(style)

        self.clock.setText(menu.format_time(game.time))
        collected = game.total - len(game.crystals)
        self.collected.setText(f"{collected} / {game.total}")
        if game.crystals:
            self.hint.setText("W A S D — движение\nEsc — пауза")
        else:
            self.hint.setText("Выход открыт!")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = Window()
    window.show()
    sys.exit(app.exec())
