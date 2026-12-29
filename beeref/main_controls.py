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
import os.path

from PyQt6 import QtCore, QtGui
from PyQt6.QtCore import Qt

from beeref import commands, widgets
from beeref.items import BeePixmapItem
from beeref import fileio


logger = logging.getLogger(__name__)


class MainControlsMixin:
    """Basic controls shared by the main view and the welcome overlay:

    * Right-click menu
    * Dropping files
    * Moving the window without title bar
    """

    def init_main_controls(self, main_window):
        self.main_window = main_window
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)
        self.customContextMenuRequested.connect(
            self.control_target.on_context_menu)
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        self.movewin_active = False
        self._rmb_press_global = None
        self._rmb_dragging_window = False
        self._edge_resize_cursor_active = False

    def on_action_movewin_mode(self):
        if self.movewin_active:
            # Pressing the same shortcut again should end the action
            self.exit_movewin_mode()
        else:
            self.enter_movewin_mode()

    @property
    def viewport_or_self(self):
        if hasattr(self, 'viewport'):
            return self.viewport()
        return self

    def enter_movewin_mode(self):
        logger.debug('Entering movewin mode')
        self.setMouseTracking(True)
        self.movewin_active = True
        self.viewport_or_self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.event_start = QtCore.QPointF(self.cursor().pos())
        if hasattr(self, 'disable_mouse_events'):
            self.disable_mouse_events()

    def exit_movewin_mode(self):
        logger.debug('Exiting movewin mode')
        self.setMouseTracking(False)
        self.movewin_active = False
        self.viewport_or_self.unsetCursor()
        if hasattr(self, 'enable_mouse_events'):
            self.enable_mouse_events()

    def dragEnterEvent(self, event):
        mimedata = event.mimeData()
        logger.debug(f'Drag enter event: {mimedata.formats()}')
        if (mimedata.hasUrls()
                or mimedata.hasImage()
                or mimedata.hasHtml()
                or mimedata.hasFormat('application/x-qt-windows-mime;value="FileContents"')):
            event.acceptProposedAction()
        else:
            msg = 'Attempted drop not an image or video'
            logger.info(msg)
            widgets.BeeNotification(self.control_target, msg)

    def dragMoveEvent(self, event):
        event.acceptProposedAction()

    def dropEvent(self, event):
        mimedata = event.mimeData()
        logger.debug(f'Handling file drop: {mimedata.formats()}')
        pos = QtCore.QPoint(round(event.position().x()),
                            round(event.position().y()))
        if (mimedata.hasUrls()
                or mimedata.hasHtml()
                or mimedata.hasFormat('application/x-qt-windows-mime;value="FileContents"')):
            if mimedata.hasUrls():
                logger.debug(f'Found dropped urls: {mimedata.urls()}')
                path = mimedata.urls()[0]
                if (len(mimedata.urls()) == 1
                        and path.isLocalFile()
                        and fileio.is_board_file(path.toLocalFile())):
                    local_file = os.path.normpath(path.toLocalFile())
                    if (not self.control_target.scene.items()
                            or self.control_target.get_confirmation_unsaved_changes(
                                'There are unsaved changes. '
                                'Are you sure you want to open a new board?')):
                        self.control_target.open_from_file(local_file)
                    return

            drop_sources = fileio.capture_mime_drop_bundle(mimedata)
            if drop_sources:
                self.control_target.do_insert_images(drop_sources, pos)
                return

        if mimedata.hasImage():
            img = QtGui.QImage(mimedata.imageData())
            item = BeePixmapItem(img)
            pos = self.control_target.mapToScene(pos)
            self.control_target.undo_stack.push(
                commands.InsertItems(self.control_target.scene, [item], pos))
        else:
            logger.info('Drop not an image or video')

    def mousePressEventMainControls(self, event):
        if self.movewin_active:
            self.exit_movewin_mode()
            event.accept()
            return True

        if (event.button() == Qt.MouseButton.LeftButton
                and self.main_window is not None
                and hasattr(self.main_window, 'get_frameless_resize_edges')):
            gpos = self.mapToGlobal(event.position()).toPoint()
            edges, _ = self.main_window.get_frameless_resize_edges(gpos)
            if edges and self.main_window.windowHandle() is not None:
                self.main_window.windowHandle().startSystemResize(edges)
                event.accept()
                return True

        if event.button() == Qt.MouseButton.RightButton:
            self._rmb_press_global = self.mapToGlobal(event.position())
            self._rmb_dragging_window = False
            event.accept()
            return True

        action, inverted =\
            self.control_target.keyboard_settings.mouse_action_for_event(event)
        if action == 'movewindow':
            if not getattr(self.control_target, 'window_locked', False):
                self.enter_movewin_mode()
            event.accept()
            return True

    def mouseMoveEventMainControls(self, event):
        if self.movewin_active:
            if not getattr(self.control_target, 'window_locked', False):
                pos = self.mapToGlobal(event.position())
                delta = pos - self.event_start
                self.event_start = pos
                self.main_window.move(self.main_window.x() + int(delta.x()),
                                      self.main_window.y() + int(delta.y()))
            event.accept()
            return True

        if (self._rmb_press_global is not None
                and (event.buttons() & Qt.MouseButton.RightButton)):
            pos = self.mapToGlobal(event.position())
            rmb_drag_enabled = self.control_target.settings.valueOrDefault(
                'Window/right_click_drag_move')
            win_locked = getattr(self.control_target, 'window_locked', False)
            if rmb_drag_enabled and not win_locked:
                if (self._rmb_dragging_window
                        or (pos - self._rmb_press_global).manhattanLength() > 5):
                    if not self._rmb_dragging_window:
                        self._rmb_dragging_window = True
                        self.viewport_or_self.setCursor(Qt.CursorShape.SizeAllCursor)
                    delta = pos - self._rmb_press_global
                    self._rmb_press_global = pos
                    if self.main_window is not None:
                        self.main_window.move(
                            self.main_window.x() + int(delta.x()),
                            self.main_window.y() + int(delta.y()),
                        )
                    event.accept()
                    return True

        if (event.buttons() == Qt.MouseButton.NoButton
                and self.main_window is not None
                and hasattr(self.main_window, 'get_frameless_resize_edges')):
            gpos = self.mapToGlobal(event.position()).toPoint()
            edges, cursor = self.main_window.get_frameless_resize_edges(gpos)
            if edges and cursor is not None:
                self._edge_resize_cursor_active = True
                self.viewport_or_self.setCursor(cursor)
                return True
            elif self._edge_resize_cursor_active:
                self._edge_resize_cursor_active = False
                self.viewport_or_self.unsetCursor()

    def mouseReleaseEventMainControls(self, event):
        if self.movewin_active:
            self.exit_movewin_mode()
            event.accept()
            return True

        if event.button() == Qt.MouseButton.RightButton:
            was_dragging = self._rmb_dragging_window
            self._rmb_press_global = None
            self._rmb_dragging_window = False
            if was_dragging:
                self.viewport_or_self.unsetCursor()
            else:
                local_pt = QtCore.QPoint(
                    round(event.position().x()),
                    round(event.position().y()),
                )
                # Map from self (which may be WelcomeOverlay) to control_target
                global_pt = self.mapToGlobal(QtCore.QPointF(local_pt)).toPoint()
                target_pt = self.control_target.mapFromGlobal(global_pt)
                self.control_target.on_context_menu(target_pt)
            event.accept()
            return True

    def keyPressEventMainControls(self, event):
        if self.movewin_active:
            self.exit_movewin_mode()
            event.accept()
            return True
