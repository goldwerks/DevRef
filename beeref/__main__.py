#!/usr/bin/env python3

# This file is part of BeeRef.
#
# BeeRef is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# BeeRef is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with BeeRef.  If not, see <https://www.gnu.org/licenses/>.

import logging
import os
import platform
import signal
import sys

if sys.platform.startswith('win') and 'QT_MEDIA_BACKEND' not in os.environ:
    # PyQt6 wheels on Windows ship windowsmediaplugin.dll (Media Foundation)
    # without external GPL FFmpeg DLLs; select the native Windows backend
    # automatically so MP4/MOV/WMV/AVI hardware decoding works out of the box.
    os.environ['QT_MEDIA_BACKEND'] = 'windows'

from PyQt6 import QtCore, QtGui, QtWidgets
from PyQt6.QtCore import Qt

from beeref import constants
from beeref.assets import BeeAssets
from beeref.config import CommandlineArgs, BeeSettings, logfile_name
from beeref.utils import create_palette_from_dict
from beeref.view import BeeGraphicsView
from beeref.widgets.titlebar import DevRefTitleBar

logger = logging.getLogger(__name__)


class BeeRefApplication(QtWidgets.QApplication):

    def event(self, event):
        if event.type() == QtCore.QEvent.Type.FileOpen:
            for widget in self.topLevelWidgets():
                if isinstance(widget, BeeRefMainWindow):
                    widget.view.open_from_file(event.file())
                    return True
            return False
        else:
            return super().event(event)


class BeeRefMainWindow(QtWidgets.QMainWindow):

    RESIZE_BORDER = 7

    def __init__(self, app):
        super().__init__()
        app.setOrganizationName(constants.APPNAME)
        app.setApplicationName(constants.APPNAME)
        self.setWindowIcon(BeeAssets().logo)
        self._click_through_active = False
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, on=True)

        self.title_bar = DevRefTitleBar(self)
        self.windowTitleChanged.connect(self.title_bar.set_title)
        self.view = BeeGraphicsView(app, self)

        container = QtWidgets.QWidget(self)
        container.setObjectName('DevRefRootContainer')
        self._root_layout = QtWidgets.QVBoxLayout(container)
        self._root_layout.setContentsMargins(1, 1, 1, 1)
        self._root_layout.setSpacing(0)
        self._root_layout.addWidget(self.title_bar)
        self._root_layout.addWidget(self.view, 1)
        self.setCentralWidget(container)

        default_window_size = QtCore.QSize(820, 540)
        geom = self.view.settings.value('MainWindow/geometry')
        if geom is None:
            self.resize(default_window_size)
        else:
            if not self.restoreGeometry(geom):
                self.resize(default_window_size)

        show_tb = self.view.settings.valueOrDefault('View/show_titlebar')
        self.set_titlebar_visible(show_tb)
        from beeref.actions.actions import actions
        if 'show_titlebar' in actions and actions['show_titlebar'].qaction:
            qact = actions['show_titlebar'].qaction
            qact.blockSignals(True)
            qact.setChecked(show_tb)
            qact.blockSignals(False)
        self.update_frameless_border_style()
        self.show()

    def set_titlebar_visible(self, visible):
        self.title_bar.setVisible(bool(visible))
        self.update_frameless_border_style()

    def update_frameless_border_style(self):
        """Draw a subtle 1px PureRef-style border around our custom-framed window."""
        frameless = bool(self.windowFlags() & Qt.WindowType.FramelessWindowHint)
        if frameless and not self.isFullScreen() and not self.isMaximized():
            preset = BeeSettings().valueOrDefault('View/theme_preset')
            border_col = constants.THEME_PRESETS.get(preset, {}).get('border', '#383838')
            self.setStyleSheet(f'#DevRefRootContainer {{ border: 1px solid {border_col}; }}')
            if hasattr(self, '_root_layout'):
                self._root_layout.setContentsMargins(1, 1, 1, 1)
        else:
            self.setStyleSheet('')
            if hasattr(self, '_root_layout'):
                self._root_layout.setContentsMargins(0, 0, 0, 0)

    def set_windows_click_through(self, enabled):
        """Toggle Qt6 WindowTransparentForInput so mouse clicks pass through
        to apps underneath while keyboard shortcuts (Ctrl+T / Esc when focused
        via Taskbar) turn click-through back off—matching PureRef's Ctrl+T mode.
        """
        self._click_through_active = bool(enabled)
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, on=bool(enabled))
        self.show()

    def get_frameless_resize_edges(self, global_point):
        """Return (Qt.Edge flags, CursorShape) when near an edge of a frameless window."""
        if (not (self.windowFlags() & Qt.WindowType.FramelessWindowHint)
                or self.isMaximized()
                or self.isFullScreen()
                or self._click_through_active
                or getattr(self, 'view', None) is None
                or getattr(self.view, 'window_locked', False)):
            return Qt.Edge(0), None

        local = self.mapFromGlobal(global_point)
        x, y = local.x(), local.y()
        w, h = self.width(), self.height()
        b = self.RESIZE_BORDER
        left = 0 <= x < b
        right = (w - b) <= x <= w
        top = 0 <= y < b
        bottom = (h - b) <= y <= h

        edges = Qt.Edge(0)
        if left:
            edges |= Qt.Edge.LeftEdge
        elif right:
            edges |= Qt.Edge.RightEdge
        if top:
            edges |= Qt.Edge.TopEdge
        elif bottom:
            edges |= Qt.Edge.BottomEdge

        if not edges:
            return edges, None

        if (top and left) or (bottom and right):
            cursor = Qt.CursorShape.SizeFDiagCursor
        elif (top and right) or (bottom and left):
            cursor = Qt.CursorShape.SizeBDiagCursor
        elif left or right:
            cursor = Qt.CursorShape.SizeHorCursor
        else:
            cursor = Qt.CursorShape.SizeVerCursor
        return edges, cursor

    def closeEvent(self, event):
        geom = self.saveGeometry()
        self.view.settings.setValue('MainWindow/geometry', geom)
        try:
            self.view.scene.clear()
        except RuntimeError:
            pass
        event.accept()

    def __del__(self):
        if hasattr(self, 'view'):
            del self.view


def safe_timer(timeout, func, *args, **kwargs):
    """Create a timer that is safe against garbage collection and
    overlapping calls.
    See: http://ralsina.me/weblog/posts/BB974.html
    """
    def timer_event():
        try:
            func(*args, **kwargs)
        finally:
            QtCore.QTimer.singleShot(timeout, timer_event)
    QtCore.QTimer.singleShot(timeout, timer_event)


def handle_sigint(signum, frame):
    logger.info('Received interrupt. Exiting...')
    QtWidgets.QApplication.quit()


def handle_uncaught_exception(exc_type, exc, traceback):
    logger.critical('Unhandled exception',
                    exc_info=(exc_type, exc, traceback))
    QtWidgets.QApplication.quit()


sys.excepthook = handle_uncaught_exception


def main():
    logger.info(f'Starting {constants.APPNAME} version {constants.VERSION}')
    logger.debug('System: %s', ' '.join(platform.uname()))
    logger.debug('Python: %s', platform.python_version())
    logger.debug('LD_LIBRARY_PATH: %s', os.environ.get('LD_LIBRARY_PATH'))
    settings = BeeSettings()
    logger.info(f'Using settings: {settings.fileName()}')
    logger.info(f'Logging to: {logfile_name()}')
    settings.on_startup()
    args = CommandlineArgs(with_check=True)  # Force checking
    assert not args.debug_raise_error, args.debug_raise_error

    os.environ["QT_DEBUG_PLUGINS"] = "1"
    app = BeeRefApplication(sys.argv)
    palette = create_palette_from_dict(constants.COLORS)
    app.setPalette(palette)
    bee = BeeRefMainWindow(app)  # NOQA:F841

    signal.signal(signal.SIGINT, handle_sigint)
    # Repeatedly run python-noop to give the interpreter time to
    # handle signals
    safe_timer(50, lambda: None)

    app.exec()
    del bee
    del app
    logger.debug('BeeRef closed')
    QtCore.qInstallMessageHandler(None)


if __name__ == '__main__':
    main()  # pragma: no cover
