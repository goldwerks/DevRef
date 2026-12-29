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

"""Sleek dark integrated title bar for DevRef with native OS window dragging
(Windows 11 Aero Snap support), double-click Maximize/Restore, quick Always-On-Top
pin button, Settings shortcut button, and Minimize / Maximize / Close controls.
"""

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt

from beeref import constants
from beeref.assets import BeeAssets


class _TitleBarIconButton(QtWidgets.QPushButton):
    """Crisp vector-drawn title bar button (Minimize, Maximize, Close, Pin, Gear)."""

    def __init__(self, kind, tooltip, parent=None, checkable=False):
        super().__init__(parent)
        self.kind = kind
        self._hovered = False
        self.setToolTip(tooltip)
        self.setCheckable(checkable)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.setFixedSize(42 if kind in ('min', 'max', 'close') else 34, 32)
        self.setFlat(True)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        rect = QtCore.QRectF(self.rect())

        # Hover / checked background
        if self.kind == 'close' and self._hovered:
            painter.fillRect(rect, QtGui.QColor(232, 17, 35))
            fg = QtGui.QColor(255, 255, 255)
        elif self.isChecked():
            bg = QtGui.QColor(52, 104, 103, 210) if not self._hovered else QtGui.QColor(68, 130, 128, 230)
            painter.fillRect(rect, bg)
            fg = QtGui.QColor(116, 234, 231)
        elif self._hovered:
            painter.fillRect(rect, QtGui.QColor(255, 255, 255, 28))
            fg = QtGui.QColor(240, 242, 245)
        else:
            fg = QtGui.QColor(190, 195, 202)

        cx = rect.center().x()
        cy = rect.center().y()
        pen = QtGui.QPen(fg, 1.3)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        if self.kind == 'min':
            painter.drawLine(QtCore.QPointF(cx - 5, cy), QtCore.QPointF(cx + 5, cy))

        elif self.kind == 'max':
            win = self.window()
            is_max = win is not None and win.isMaximized()
            if is_max:
                # Overlapping restore squares
                painter.drawRect(QtCore.QRectF(cx - 3, cy - 5, 8, 8))
                painter.fillRect(QtCore.QRectF(cx - 5, cy - 3, 8, 8), QtGui.QColor(26, 28, 32))
                painter.drawRect(QtCore.QRectF(cx - 5, cy - 3, 8, 8))
            else:
                painter.drawRect(QtCore.QRectF(cx - 5, cy - 5, 10, 10))

        elif self.kind == 'close':
            painter.drawLine(QtCore.QPointF(cx - 4.8, cy - 4.8), QtCore.QPointF(cx + 4.8, cy + 4.8))
            painter.drawLine(QtCore.QPointF(cx + 4.8, cy - 4.8), QtCore.QPointF(cx - 4.8, cy + 4.8))

        elif self.kind == 'pin':
            # Thumbtack / pin icon
            painter.drawLine(QtCore.QPointF(cx - 3.5, cy - 5), QtCore.QPointF(cx + 3.5, cy - 5))
            painter.drawLine(QtCore.QPointF(cx - 2.5, cy - 5), QtCore.QPointF(cx - 3.5, cy + 0.5))
            painter.drawLine(QtCore.QPointF(cx + 2.5, cy - 5), QtCore.QPointF(cx + 3.5, cy + 0.5))
            painter.drawLine(QtCore.QPointF(cx - 4.5, cy + 0.5), QtCore.QPointF(cx + 4.5, cy + 0.5))
            painter.drawLine(QtCore.QPointF(cx, cy + 0.5), QtCore.QPointF(cx, cy + 5.5))

        elif self.kind == 'menu':
            # Hamburger quick-menu icon
            for dy in (-4.0, 0.0, 4.0):
                painter.drawLine(QtCore.QPointF(cx - 5, cy + dy), QtCore.QPointF(cx + 5, cy + dy))

        painter.end()


class DevRefTitleBar(QtWidgets.QWidget):
    """Custom dark title bar providing easy window dragging + Min/Max/Close."""

    HEIGHT = 32

    def __init__(self, main_window):
        super().__init__(main_window)
        self.main_window = main_window
        self._manual_drag_offset = None
        self._edge_cursor_active = False

        self.setFixedHeight(self.HEIGHT)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName('DevRefTitleBar')
        self.setStyleSheet(
            '#DevRefTitleBar {'
            '  background-color: #1a1c20;'
            '  border-bottom: 1px solid #2e3138;'
            '}'
        )

        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(8, 0, 0, 0)
        layout.setSpacing(2)

        # App icon
        self.icon_label = QtWidgets.QLabel(self)
        pm = BeeAssets().logo.pixmap(18, 18)
        self.icon_label.setPixmap(pm)
        self.icon_label.setFixedSize(22, 22)
        self.icon_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(self.icon_label)

        # Menu button (opens the full right-click menu cleanly from top-left too!)
        self.btn_menu = _TitleBarIconButton('menu', 'Open Menu (or Right-Click canvas)', self)
        self.btn_menu.clicked.connect(self._on_open_menu)
        layout.addWidget(self.btn_menu)

        layout.addSpacing(4)

        # Window / Board Title (transparent to mouse so dragging text drags the window!)
        self.title_label = QtWidgets.QLabel(constants.APPNAME, self)
        self.title_label.setStyleSheet(
            'color: #cfd4dc; font-size: 12px; font-weight: 600; background: transparent;'
        )
        self.title_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(self.title_label, 1)

        # Quick Always-on-Top Pin button
        self.btn_pin = _TitleBarIconButton(
            'pin', 'Always On Top (Ctrl+Shift+A)', self, checkable=True
        )
        self.btn_pin.clicked.connect(self._on_toggle_pin)
        layout.addWidget(self.btn_pin)

        # Minimize, Maximize/Restore, Close buttons
        self.btn_min = _TitleBarIconButton('min', 'Minimize (Ctrl+M)', self)
        self.btn_min.clicked.connect(self._on_minimize)
        layout.addWidget(self.btn_min)

        self.btn_max = _TitleBarIconButton('max', 'Maximize / Restore (Ctrl+F)', self)
        self.btn_max.clicked.connect(self._on_maximize_restore)
        layout.addWidget(self.btn_max)

        self.btn_close = _TitleBarIconButton('close', 'Close (Ctrl+Q)', self)
        self.btn_close.clicked.connect(self._on_close)
        layout.addWidget(self.btn_close)

    def set_title(self, title):
        self.title_label.setText(title or constants.APPNAME)

    def sync_pin_checked(self, checked):
        self.btn_pin.blockSignals(True)
        self.btn_pin.setChecked(bool(checked))
        self.btn_pin.blockSignals(False)
        self.btn_pin.update()

    def _on_open_menu(self):
        view = getattr(self.main_window, 'view', None)
        if view is not None and hasattr(view, 'context_menu'):
            pos = self.btn_menu.mapToGlobal(QtCore.QPoint(0, self.btn_menu.height()))
            view.context_menu.exec(pos)

    def _on_toggle_pin(self, checked):
        from beeref.actions.actions import actions
        if 'always_on_top' in actions and actions['always_on_top'].qaction:
            actions['always_on_top'].qaction.setChecked(checked)

    def _on_minimize(self):
        self.main_window.showMinimized()

    def _on_maximize_restore(self):
        view = getattr(self.main_window, 'view', None)
        if view is not None:
            view.on_action_maximize_window()
        elif self.main_window.isMaximized():
            self.main_window.showNormal()
        else:
            self.main_window.showMaximized()
        self.btn_max.update()

    def _on_close(self):
        view = getattr(self.main_window, 'view', None)
        if view is not None:
            view.on_action_quit()
        else:
            self.main_window.close()

    # ------------------------------------------------------------------
    # Easy Window Dragging (Native OS Aero Snap!) + Top-Edge Resizing
    # ------------------------------------------------------------------

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if getattr(self.main_window.view, 'window_locked', False):
                event.accept()
                return

            gpos = self.mapToGlobal(event.position()).toPoint()
            if hasattr(self.main_window, 'get_frameless_resize_edges'):
                edges, _ = self.main_window.get_frameless_resize_edges(gpos)
                if edges and self.main_window.windowHandle() is not None:
                    self.main_window.windowHandle().startSystemResize(edges)
                    event.accept()
                    return

            wh = self.main_window.windowHandle()
            if wh is not None and wh.startSystemMove():
                event.accept()
                return

            # Fallback manual drag (e.g. in headless environments)
            self._manual_drag_offset = gpos - self.main_window.frameGeometry().topLeft()
            event.accept()
            return

        if event.button() == Qt.MouseButton.RightButton:
            view = getattr(self.main_window, 'view', None)
            if view is not None and hasattr(view, 'context_menu'):
                view.context_menu.exec(self.mapToGlobal(event.position().toPoint()))
            event.accept()
            return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        gpos = self.mapToGlobal(event.position()).toPoint()
        if self._manual_drag_offset is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            self.main_window.move(gpos - self._manual_drag_offset)
            event.accept()
            return

        if event.buttons() == Qt.MouseButton.NoButton and hasattr(self.main_window, 'get_frameless_resize_edges'):
            edges, cursor = self.main_window.get_frameless_resize_edges(gpos)
            if edges and cursor is not None:
                self._edge_cursor_active = True
                self.setCursor(cursor)
                return
            elif self._edge_cursor_active:
                self._edge_cursor_active = False
                self.unsetCursor()

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._manual_drag_offset = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if not getattr(self.main_window.view, 'window_locked', False):
                self._on_maximize_restore()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)
