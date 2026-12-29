# This file is part of DevRef (forked from BeeRef).
#
# DevRef is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# DevRef is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with DevRef.  If not, see <https://www.gnu.org/licenses/>.

"""PureRef 2.0-style Command Palette (Ctrl+Shift+P) for quick searchable
execution of any DevRef action and shortcut discovery.
"""

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt

from beeref.actions.actions import actions


class CommandPaletteDialog(QtWidgets.QDialog):
    """Floating searchable command launcher modeled after PureRef 2.x."""

    def __init__(self, view):
        super().__init__(view)
        self.view = view
        self.setWindowTitle('Command Palette')
        self.setWindowFlags(
            Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.resize(480, 340)

        self.setStyleSheet(
            'QDialog { background-color: #222428; border: 1px solid #53a7a5; border-radius: 6px; }'
            'QLineEdit { background-color: #181a1d; color: #f0f2f5; border: 1px solid #3c4048; '
            'border-radius: 4px; padding: 8px 10px; font-size: 13px; }'
            'QListWidget { background-color: #222428; color: #dcdfe4; border: none; font-size: 12px; }'
            'QListWidget::item { padding: 6px 10px; border-radius: 4px; }'
            'QListWidget::item:selected { background-color: #346867; color: #ffffff; }'
        )

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)

        self.search_input = QtWidgets.QLineEdit(self)
        self.search_input.setPlaceholderText('Type a command or shortcut (e.g. Pack, Crop, Glass, Autoplay)...')
        self.search_input.textChanged.connect(self._filter_items)
        self.search_input.installEventFilter(self)
        layout.addWidget(self.search_input)

        self.list_widget = QtWidgets.QListWidget(self)
        self.list_widget.itemActivated.connect(self._execute_item)
        self.list_widget.itemClicked.connect(self._execute_item)
        layout.addWidget(self.list_widget)

        self._entries = []
        for act in actions.values():
            if act.qaction is None or act.id.startswith('recent_files_'):
                continue
            path_str = ' › '.join(
                p.replace('&', '') for p in (act.menu_path + [act.text])
            ).removesuffix('...')
            sc_list = act.get_shortcuts()
            sc_str = '  |  '.join(sc_list) if sc_list else ''
            self._entries.append((path_str, sc_str, act))

        self._filter_items('')

        # Center inside main window
        win = view.window()
        if win is not None:
            geo = win.geometry()
            self.move(
                geo.center().x() - self.width() // 2,
                geo.top() + max(40, geo.height() // 6),
            )
        self.show()
        self.search_input.setFocus()

    def _filter_items(self, query):
        self.list_widget.clear()
        terms = query.strip().lower().split()
        for label, sc_str, act in self._entries:
            haystack = f'{label} {sc_str}'.lower()
            if all(t in haystack for t in terms):
                display = f'{label}    [{sc_str}]' if sc_str else label
                item = QtWidgets.QListWidgetItem(display)
                enabled = act.qaction.isEnabled() if act.qaction else False
                if not enabled:
                    item.setForeground(QtGui.QColor(125, 130, 138))
                item.setData(Qt.ItemDataRole.UserRole, act)
                self.list_widget.addItem(item)
        if self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)

    def _execute_item(self, list_item):
        if list_item is None:
            return
        act = list_item.data(Qt.ItemDataRole.UserRole)
        self.close()
        if act and act.qaction and act.qaction.isEnabled():
            act.qaction.trigger()

    def eventFilter(self, obj, event):
        if obj is self.search_input and event.type() == QtCore.QEvent.Type.KeyPress:
            key = event.key()
            if key == Qt.Key.Key_Down:
                row = min(self.list_widget.count() - 1, self.list_widget.currentRow() + 1)
                self.list_widget.setCurrentRow(row)
                return True
            if key == Qt.Key.Key_Up:
                row = max(0, self.list_widget.currentRow() - 1)
                self.list_widget.setCurrentRow(row)
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self._execute_item(self.list_widget.currentItem())
                return True
            if key == Qt.Key.Key_Escape:
                self.close()
                return True
        return super().eventFilter(obj, event)
