# SPDX-License-Identifier: GPL-2.0-or-later
"""The settings page's questions and answers. What they do is options.py's part."""
from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot
from .options import NUMBERS, Options


class SettingsFace(QObject):
    changed = Signal()

    def __init__(self, path, parent=None):
        super().__init__(parent)
        self.path, self.options, self.imported = path, None, ""

    def _later(self, ms, do):
        timer = QTimer(self, singleShot=True, interval=ms)
        timer.timeout.connect(do)
        timer.start()
        return timer

    @Slot()
    def look(self):
        """The page opens: as things are now."""
        self.options, self.imported = Options(self.path, self._later, lambda timer: timer.stop()), ""
        self.changed.emit()

    @Slot(bool)
    def screen(self, on):
        self.options.screen(on)
        self.options.screening = on
        self.changed.emit()

    @Slot(bool)
    def notify(self, on):
        self.options.notify(on)
        self.options.notes = on
        self.changed.emit()

    @Slot(int, int)
    def number(self, at, value):
        key = NUMBERS[at][0]
        if self.options and value != int(self.options.numbers[key]):
            self.options.numbers[key] = value
            self.options.number(key, value)
            self.changed.emit()

    @Slot(QUrl)
    def cards(self, file):
        self.imported = self.options.take_cards(file.toLocalFile())
        self.changed.emit()

    def _numbers(self):
        return [{"title": title, "low": low, "high": high, "step": step} for _key, title, low, high, step in NUMBERS]

    def _values(self):
        return [int(self.options.numbers[key]) for key, *_ in NUMBERS] if self.options else [low for _k, _t, low, *_ in NUMBERS]

    screening = Property(bool, lambda self: bool(self.options and self.options.screening), notify=changed)
    notes = Property(bool, lambda self: bool(self.options and self.options.notes), notify=changed)
    numbers = Property("QVariantList", _numbers, constant=True)
    values = Property("QVariantList", _values, notify=changed)
    importWords = Property(str, lambda self: self.imported, notify=changed)
