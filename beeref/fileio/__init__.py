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

import logging
import os

from PyQt6 import QtCore, QtGui

from beeref import commands
from beeref.fileio.errors import BeeFileIOError
from beeref.fileio.image import (
    capture_mime_drop_bundle,
    download_or_decode_web_item,
    load_image,
)
from beeref.fileio.pur import is_pur_file, load_pur, save_pur
from beeref.fileio.sql import SQLiteIO, is_bee_file
from beeref.items import BeePixmapItem
from beeref.video import BeeVideoItem, is_animated_image_file, is_playable_media


__all__ = [
    'is_bee_file',
    'is_pur_file',
    'is_board_file',
    'load_bee',
    'save_bee',
    'load_pur',
    'save_pur',
    'load_board',
    'save_board',
    'load_images',
    'capture_mime_drop_bundle',
    'ThreadedIO',
    'BeeFileIOError',
]

logger = logging.getLogger(__name__)


def is_board_file(path):
    """Return True if path is a .devref, .bee, or .pur board file."""
    return is_bee_file(path) or is_pur_file(path)


def load_bee(filename, scene, worker=None):
    """Load DevRef / BeeRef SQLite native file."""
    logger.info(f'Loading from file {filename}...')
    io = SQLiteIO(filename, scene, readonly=True, worker=worker)
    return io.read()


def save_bee(filename, scene, create_new=False, worker=None):
    """Save DevRef / BeeRef SQLite native file."""
    logger.info(f'Saving to file {filename}...')
    logger.debug(f'Create new: {create_new}')
    io = SQLiteIO(filename, scene, create_new, worker=worker)
    io.write()
    logger.info('End save')


def load_board(filename, scene, worker=None):
    """Load either a PureRef (.pur) board or a DevRef/BeeRef (.devref/.bee) board."""
    if is_pur_file(filename):
        return load_pur(filename, scene, worker=worker)
    return load_bee(filename, scene, worker=worker)


def save_board(filename, scene, create_new=False, worker=None):
    """Save either a PureRef (.pur) board or a DevRef/BeeRef (.devref/.bee) board."""
    if is_pur_file(filename):
        return save_pur(filename, scene, create_new=create_new, worker=worker)
    return save_bee(filename, scene, create_new=create_new, worker=worker)


def _extract_local_path(filename):
    if isinstance(filename, str):
        return os.path.normpath(filename)
    if hasattr(filename, 'isLocalFile') and filename.isLocalFile():
        return os.path.normpath(filename.toLocalFile())
    return None


def _is_web_source(entry):
    if isinstance(entry, dict):
        return True
    if isinstance(entry, str) and entry.startswith(('http://', 'https://', 'data:')):
        return True
    if hasattr(entry, 'isLocalFile') and not entry.isLocalFile():
        return True
    return False


def load_images(filenames, pos, scene, worker):
    """Add local or web-dragged images and videos (.mp4, .mov, .webm, .gif) to scene."""

    errors = []
    items = []
    worker.begin_processing.emit(len(filenames))
    for i, filename in enumerate(filenames):
        local_path = _extract_local_path(filename)
        if local_path and os.path.isfile(local_path) and is_playable_media(local_path):
            logger.info(f'Loading playable video/animation from file {local_path}')
            poster = QtGui.QImage(local_path) if is_animated_image_file(local_path) else None
            item = BeeVideoItem(poster, filename=local_path)
            item.set_pos_center(pos)
            scene.add_item_later({'item': item, 'type': 'video'}, selected=True)
            items.append(item)
            worker.progress.emit(i)
        elif _is_web_source(filename):
            logger.info(f'Loading web-dropped media {filename}')
            kind, payload, resolved = download_or_decode_web_item(filename)
            worker.progress.emit(i)
            if kind == 'playable':
                poster = QtGui.QImage(payload) if is_animated_image_file(payload) else None
                item = BeeVideoItem(poster, filename=payload)
                item.set_pos_center(pos)
                scene.add_item_later({'item': item, 'type': 'video'}, selected=True)
                items.append(item)
            else:
                if payload.isNull():
                    logger.info(f'Could not load web media {resolved}')
                    errors.append(resolved)
                    continue
                item = BeePixmapItem(payload, resolved)
                item.set_pos_center(pos)
                scene.add_item_later({'item': item, 'type': 'pixmap'}, selected=True)
                items.append(item)
        else:
            logger.info(f'Loading image from file {filename}')
            img, resolved = load_image(filename)
            worker.progress.emit(i)
            if img.isNull():
                logger.info(f'Could not load file {resolved}')
                errors.append(resolved)
                continue

            item = BeePixmapItem(img, resolved)
            item.set_pos_center(pos)
            scene.add_item_later({'item': item, 'type': 'pixmap'}, selected=True)
            items.append(item)

        if worker.canceled:
            break
        # Give main thread time to process items:
        worker.msleep(10)

    if items:
        scene.undo_stack.push(
            commands.InsertItems(scene, items, ignore_first_redo=True))
    worker.finished.emit('', errors)


class ThreadedIO(QtCore.QThread):
    """Dedicated thread for loading and saving."""

    progress = QtCore.pyqtSignal(int)
    finished = QtCore.pyqtSignal(str, list)
    begin_processing = QtCore.pyqtSignal(int)
    user_input_required = QtCore.pyqtSignal(str)

    def __init__(self, func, *args, **kwargs):
        super().__init__()
        self.func = func
        self.args = args
        self.kwargs = kwargs
        self.kwargs['worker'] = self
        self.canceled = False

    def run(self):
        self.func(*self.args, **self.kwargs)

    def on_canceled(self):
        self.canceled = True
