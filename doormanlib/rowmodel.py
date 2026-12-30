# SPDX-License-Identifier: GPL-2.0-or-later
"""Lines as Qt's lists show them. A line stays the same line when something about it changes, comes or goes: a list whose lines are
replaced loses its place and the finger on it."""
from PySide6.QtCore import QAbstractListModel, QByteArray, QModelIndex, Qt


class RowModel(QAbstractListModel):
    def __init__(self, names, parent=None):
        """names: of a line's parts; the first one is the key that tells two lines apart."""
        super().__init__(parent)
        self.names, self.lines = names, []
        self.roles = {Qt.ItemDataRole.UserRole + 1 + i: name for i, name in enumerate(names)}

    def roleNames(self):
        return {role: QByteArray(name.encode()) for role, name in self.roles.items()}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.lines)

    def data(self, index, role):
        return self.lines[index.row()].get(self.roles.get(role)) if index.isValid() and index.row() < len(self.lines) else None

    def key(self, line):
        return line[self.names[0]]

    def at(self, key):
        return next((i for i, line in enumerate(self.lines) if self.key(line) == key), -1)

    def anew(self, lines):
        """Another list altogether: it starts from its beginning."""
        self.beginResetModel()
        self.lines = list(lines)
        self.endResetModel()

    def take(self, lines):
        """lines: all of them, in their order. Only what is new or different changes, one line at a time."""
        if not self.lines:
            return self.anew(lines) if lines else None
        wanted = {self.key(line): line for line in lines}
        for i in reversed(range(len(self.lines))):
            new = wanted.get(self.key(self.lines[i]))
            if new is None:
                self.beginRemoveRows(QModelIndex(), i, i)
                del self.lines[i]
                self.endRemoveRows()
            elif new != self.lines[i]:
                self.lines[i] = new
                self.dataChanged.emit(self.index(i), self.index(i))
        here = {self.key(line) for line in self.lines}
        for i, line in enumerate(lines):
            key = self.key(line)
            if i < len(self.lines) and self.key(self.lines[i]) == key:
                continue
            if key not in here:
                self.beginInsertRows(QModelIndex(), i, i)
                self.lines.insert(i, line)
                self.endInsertRows()
            else:
                now = self.at(key)
                self.beginMoveRows(QModelIndex(), now, now, QModelIndex(), i)
                self.lines.insert(i, self.lines.pop(now))
                self.endMoveRows()
        return None
