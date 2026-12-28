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

"""Native video (.mp4, .mov, .webm, .mkv, .avi) and animated image (.gif, .webp)
canvas item with interactive timeline scrubbing, frame stepping, speed, and mute.
"""

import logging
import os
import sys

if sys.platform.startswith('win') and 'QT_MEDIA_BACKEND' not in os.environ:
    os.environ['QT_MEDIA_BACKEND'] = 'windows'

from PyQt6 import QtCore, QtGui, QtMultimedia, QtWidgets
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QGraphicsItem

from beeref.constants import COLORS
from beeref.items import BeePixmapItem, register_item

logger = logging.getLogger(__name__)

VIDEO_EXTENSIONS = {
    '.mp4', '.m4v', '.mov', '.webm', '.mkv',
    '.avi', '.wmv', '.mpg', '.mpeg', '.ogv', '.3gp',
}

ANIMATED_IMAGE_EXTENSIONS = {'.gif', '.webp'}

SPEED_PRESETS = [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0]


def is_video_file(path):
    """Return True if path has a known video file extension."""
    if not path:
        return False
    ext = os.path.splitext(str(path))[1].lower()
    return ext in VIDEO_EXTENSIONS


def is_animated_image_file(path):
    """Return True if path is an animated GIF or animated WebP (>1 frame)."""
    if not path or not os.path.exists(str(path)):
        return False
    ext = os.path.splitext(str(path))[1].lower()
    if ext not in ANIMATED_IMAGE_EXTENSIONS:
        return False
    reader = QtGui.QImageReader(str(path))
    if not reader.supportsAnimation():
        return False
    first = reader.read()
    if first.isNull():
        return False
    second = reader.read()
    return not second.isNull()


def is_playable_media(path):
    """Return True if path should be loaded as a playable BeeVideoItem."""
    return is_video_file(path) or is_animated_image_file(path)


def get_supported_video_formats():
    """Return space-separated wildcard patterns for QFileDialog."""
    patterns = []
    for ext in sorted(VIDEO_EXTENSIONS | ANIMATED_IMAGE_EXTENSIONS):
        patterns.append(f'*{ext}')
        patterns.append(f'*{ext.upper()}')
    return ' '.join(patterns)


def make_video_placeholder(filename=None, width=640, height=360):
    """Create a clean dark 16:9 placeholder QImage before frame 0 decodes."""
    img = QtGui.QImage(width, height, QtGui.QImage.Format.Format_ARGB32)
    img.fill(QtGui.QColor(32, 34, 38))
    painter = QtGui.QPainter(img)
    painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)

    # Subtle border
    pen = QtGui.QPen(QtGui.QColor(83, 167, 165, 160))
    pen.setWidth(3)
    painter.setPen(pen)
    painter.drawRoundedRect(6, 6, width - 12, height - 12, 10, 10)

    # Play icon circle
    cx, cy = width // 2, height // 2 - 12
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QtGui.QColor(83, 167, 165, 210))
    painter.drawEllipse(QtCore.QPoint(cx, cy), 34, 34)

    painter.setBrush(QtGui.QColor(25, 25, 28))
    tri = QtGui.QPolygonF([
        QtCore.QPointF(cx - 10, cy - 15),
        QtCore.QPointF(cx - 10, cy + 15),
        QtCore.QPointF(cx + 16, cy),
    ])
    painter.drawPolygon(tri)

    # Label
    label = os.path.basename(filename) if filename else 'Video'
    font = QtGui.QFont('Segoe UI', 12)
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(QtGui.QColor(220, 220, 225))
    painter.drawText(
        QtCore.QRect(20, cy + 44, width - 40, 36),
        Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
        label,
    )
    painter.end()
    return img


def _format_time_ms(ms):
    total_sec = max(0, int(ms // 1000))
    mins = total_sec // 60
    secs = total_sec % 60
    return f'{mins}:{secs:02d}'


@register_item
class BeeVideoItem(BeePixmapItem):
    """Playable video / animated GIF item on the infinite reference canvas."""

    TYPE = 'video'
    HUD_MODE = 10

    def __init__(self, image=None, filename=None, autoplay=True,
                 muted=True, loop=True, speed=1.0, **kwargs):
        has_initial_frame = image is not None and not image.isNull()
        if not has_initial_frame:
            image = make_video_placeholder(filename)
        self._has_real_frame = has_initial_frame
        self._pending_crop = None
        self._pending_position_ms = 0

        super().__init__(image, filename=filename, **kwargs)
        self.is_video = True
        self._autoplay = bool(autoplay)
        self._muted = bool(muted)
        self._loop = bool(loop)
        self._speed = float(speed) if speed else 1.0

        self._backend = None  # 'qtmultimedia' | 'qmovie' | None
        self._player = None
        self._audio = None
        self._sink = None
        self._movie = None

        self._playing = False
        self._was_playing_before_removal = False
        self._duration_ms = 0
        self._position_ms = 0
        self._fps = 30.0
        self._frame_count = 0
        self._current_frame_idx = 0

        self._hovered = False
        self._scrubbing = False

    def __str__(self):
        size = self.pixmap().size()
        return f'Video "{self.filename}" {size.width()} x {size.height()}'

    @classmethod
    def create_from_data(cls, **kwargs):
        item = kwargs.pop('item', None)
        data = kwargs.pop('data', {})
        if item is None:
            item = cls(QtGui.QImage(), data.get('filename'))
        item.filename = item.filename or data.get('filename')
        item._muted = bool(data.get('muted', True))
        item._speed = float(data.get('speed', 1.0))
        item._autoplay = bool(data.get('autoplay', True))
        item._pending_position_ms = int(data.get('position_ms', 0))
        if 'crop' in data and data['crop']:
            item.crop = QtCore.QRectF(*data['crop'])
            # Preserve exact saved crop once real video frame arrives
            item._pending_crop = list(data['crop'])
        item.setOpacity(data.get('opacity', 1))
        item.grayscale = data.get('grayscale', False)
        return item

    def get_extra_save_data(self):
        base = super().get_extra_save_data()
        base.update({
            'is_video': True,
            'muted': self._muted,
            'speed': self._speed,
            'autoplay': self._playing,
            'position_ms': self._position_ms,
        })
        return base

    def create_copy(self):
        item = BeeVideoItem(
            self.pixmap().toImage(),
            filename=self.filename,
            autoplay=self._playing,
            muted=self._muted,
            loop=self._loop,
            speed=self._speed,
        )
        item._has_real_frame = self._has_real_frame
        item.setPos(self.pos())
        item.setZValue(self.zValue())
        item.setScale(self.scale())
        item.setRotation(self.rotation())
        item.setOpacity(self.opacity())
        item.grayscale = self.grayscale
        if self.flip() == -1:
            item.do_flip()
        item.crop = QtCore.QRectF(self.crop)
        item._pending_crop = [
            self.crop.topLeft().x(),
            self.crop.topLeft().y(),
            self.crop.width(),
            self.crop.height(),
        ]
        return item

    # ------------------------------------------------------------------
    # Media Backend Lifecycle (Always runs on Qt Main GUI Thread)
    # ------------------------------------------------------------------

    def _is_main_thread(self):
        app = QtWidgets.QApplication.instance()
        return app is not None and QtCore.QThread.currentThread() == app.thread()

    def _ensure_media_initialized(self):
        if self._backend is not None or not self._is_main_thread():
            return
        if not self.filename or not os.path.exists(self.filename):
            logger.info(f'Video source missing (showing poster frame): {self.filename}')
            return

        if is_animated_image_file(self.filename):
            self._init_qmovie_backend()
        else:
            self._init_qtmultimedia_backend()

    def _init_qmovie_backend(self):
        self._backend = 'qmovie'
        self._movie = QtGui.QMovie(self.filename)
        self._movie.setCacheMode(QtGui.QMovie.CacheMode.CacheAll)
        self._frame_count = max(1, self._movie.frameCount())
        self._movie.frameChanged.connect(self._on_movie_frame_changed)
        self._movie.setSpeed(max(10, int(round(self._speed * 100))))
        self._movie.start()
        if not self._autoplay:
            self._movie.setPaused(True)
            self._playing = False
        else:
            self._playing = True

    def _init_qtmultimedia_backend(self):
        self._backend = 'qtmultimedia'
        self._player = QtMultimedia.QMediaPlayer()
        self._audio = QtMultimedia.QAudioOutput()
        self._sink = QtMultimedia.QVideoSink()

        self._audio.setVolume(0.85)
        self._audio.setMuted(self._muted)
        self._player.setAudioOutput(self._audio)
        self._player.setVideoSink(self._sink)

        loops = (
            QtMultimedia.QMediaPlayer.Loops.Infinite
            if self._loop else 1
        )
        self._player.setLoops(loops)
        self._player.setPlaybackRate(self._speed)

        self._sink.videoFrameChanged.connect(self._on_video_frame)
        self._player.durationChanged.connect(self._on_duration_changed)
        self._player.positionChanged.connect(self._on_position_changed)
        self._player.playbackStateChanged.connect(self._on_playback_state_changed)
        self._player.mediaStatusChanged.connect(self._on_media_status_changed)
        self._player.errorOccurred.connect(self._on_player_error)

        url = QtCore.QUrl.fromLocalFile(os.path.abspath(self.filename))
        self._player.setSource(url)
        if self._autoplay:
            self._player.play()
            self._playing = True
        else:
            self._player.pause()
            self._playing = False

    def cleanup_media(self):
        """Stop and release media resources cleanly."""
        if self._player is not None:
            try:
                self._player.stop()
                self._player.setSource(QtCore.QUrl())
            except RuntimeError:
                pass
            self._player = None
            self._audio = None
            self._sink = None
        if self._movie is not None:
            try:
                self._movie.stop()
            except RuntimeError:
                pass
            self._movie = None
        self._backend = None
        self._playing = False

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemSceneHasChanged:
            if value is not None:
                if self._backend is None:
                    QtCore.QTimer.singleShot(0, self._ensure_media_initialized)
                elif self._was_playing_before_removal:
                    self.play()
            else:
                self._was_playing_before_removal = self._playing
                self.pause()
        return super().itemChange(change, value)

    # ------------------------------------------------------------------
    # Frame Callbacks
    # ------------------------------------------------------------------

    def _on_movie_frame_changed(self, frame_number):
        if self._movie is None:
            return
        self._current_frame_idx = frame_number
        if self._frame_count <= 1:
            self._frame_count = max(1, self._movie.frameCount())
        img = self._movie.currentImage()
        if not img.isNull():
            self._apply_decoded_frame(img)

    def _on_video_frame(self, frame):
        if not frame.isValid():
            return
        # Extract stream frame rate when available
        fmt = frame.surfaceFormat()
        rate = fmt.frameRate()
        if rate and rate > 1.0:
            self._fps = float(rate)
        img = frame.toImage()
        if not img.isNull():
            self._apply_decoded_frame(img)

    def _apply_decoded_frame(self, img):
        old_size = self.pixmap().size()
        pixmap = QtGui.QPixmap.fromImage(img)
        new_size = pixmap.size()
        size_changed = (old_size != new_size) or (not self._has_real_frame)

        if size_changed:
            self.prepareGeometryChange()

        QtWidgets.QGraphicsPixmapItem.setPixmap(self, pixmap)

        if not self._has_real_frame:
            self._has_real_frame = True
            if self._pending_crop is not None:
                self.crop = QtCore.QRectF(*self._pending_crop)
                self._pending_crop = None
            else:
                self.reset_crop()
            if self.scene():
                for view in self.scene().views():
                    view.recalc_scene_rect()
        elif size_changed and self._pending_crop is not None:
            self.crop = QtCore.QRectF(*self._pending_crop)
            self._pending_crop = None

        if self._grayscale:
            self._update_grayscale_buffer()

        self.update()

    def _update_grayscale_buffer(self):
        img = QtGui.QImage(
            self.pixmap().size(), QtGui.QImage.Format.Format_Grayscale8)
        img.fill(QtGui.QColor(*COLORS['Scene:Canvas']))
        painter = QtGui.QPainter(img)
        painter.drawPixmap(0, 0, self.pixmap())
        painter.end()
        self._grayscale_pixmap = QtGui.QPixmap.fromImage(img)

    def _on_duration_changed(self, duration_ms):
        self._duration_ms = max(0, int(duration_ms))
        if self._pending_position_ms > 0 and self._player is not None:
            target = min(self._pending_position_ms, self._duration_ms)
            self._pending_position_ms = 0
            self._player.setPosition(target)
        self.update()

    def _on_position_changed(self, pos_ms):
        self._position_ms = max(0, int(pos_ms))
        if self._hovered or self.isSelected() or self._scrubbing:
            self.update()

    def _on_playback_state_changed(self, state):
        self._playing = (
            state == QtMultimedia.QMediaPlayer.PlaybackState.PlayingState
        )
        self.update()

    def _on_media_status_changed(self, status):
        if (status == QtMultimedia.QMediaPlayer.MediaStatus.EndOfMedia
                and self._loop and self._player is not None):
            self._player.setPosition(0)
            self._player.play()

    def _on_player_error(self, error, error_string):
        logger.warning(f'Media player error for {self.filename}: {error} - {error_string}')

    # ------------------------------------------------------------------
    # Public Playback Controls
    # ------------------------------------------------------------------

    @property
    def is_playing(self):
        return self._playing

    @property
    def is_muted(self):
        return self._muted

    @property
    def playback_speed(self):
        return self._speed

    def play(self):
        self._ensure_media_initialized()
        if self._backend == 'qtmultimedia' and self._player is not None:
            self._player.play()
            self._playing = True
        elif self._backend == 'qmovie' and self._movie is not None:
            self._movie.setPaused(False)
            self._playing = True
        self.update()

    def pause(self):
        if self._backend == 'qtmultimedia' and self._player is not None:
            self._player.pause()
            self._playing = False
        elif self._backend == 'qmovie' and self._movie is not None:
            self._movie.setPaused(True)
            self._playing = False
        self.update()

    def toggle_play_pause(self):
        if self._playing:
            self.pause()
        else:
            self.play()

    def toggle_mute(self):
        self._muted = not self._muted
        if self._audio is not None:
            self._audio.setMuted(self._muted)
        self.update()

    def set_speed(self, speed):
        self._speed = max(0.1, min(4.0, float(speed)))
        if self._backend == 'qtmultimedia' and self._player is not None:
            self._player.setPlaybackRate(self._speed)
        elif self._backend == 'qmovie' and self._movie is not None:
            self._movie.setSpeed(max(10, int(round(self._speed * 100))))
        self.update()

    def cycle_speed(self, step=1):
        # Find nearest preset
        nearest_idx = min(
            range(len(SPEED_PRESETS)),
            key=lambda i: abs(SPEED_PRESETS[i] - self._speed),
        )
        next_idx = (nearest_idx + step) % len(SPEED_PRESETS)
        self.set_speed(SPEED_PRESETS[next_idx])

    def step_frame(self, delta=1):
        """Pause playback and step forward (+1) or backward (-1) by one frame."""
        self._ensure_media_initialized()
        self.pause()
        if self._backend == 'qmovie' and self._movie is not None:
            count = max(1, self._movie.frameCount())
            target = (self._current_frame_idx + delta) % count
            self._movie.jumpToFrame(target)
        elif self._backend == 'qtmultimedia' and self._player is not None:
            frame_ms = max(10, int(round(1000.0 / max(1.0, self._fps))))
            new_pos = self._position_ms + delta * frame_ms
            if self._duration_ms > 0:
                new_pos = max(0, min(self._duration_ms, new_pos))
            else:
                new_pos = max(0, new_pos)
            self._player.setPosition(new_pos)
            self._position_ms = new_pos
        self.update()

    def seek_ratio(self, ratio):
        """Seek to normalized timeline position in [0.0, 1.0]."""
        ratio = max(0.0, min(1.0, float(ratio)))
        self._ensure_media_initialized()
        if self._backend == 'qmovie' and self._movie is not None:
            count = max(1, self._movie.frameCount())
            target = min(count - 1, int(round(ratio * (count - 1))))
            self._movie.jumpToFrame(target)
        elif self._backend == 'qtmultimedia' and self._player is not None:
            if self._duration_ms > 0:
                target_ms = int(round(ratio * self._duration_ms))
                self._player.setPosition(target_ms)
                self._position_ms = target_ms
        self.update()

    def progress_ratio(self):
        if self._backend == 'qmovie' and self._movie is not None:
            count = max(1, self._movie.frameCount())
            if count <= 1:
                return 0.0
            return max(0.0, min(1.0, self._current_frame_idx / (count - 1)))
        if self._duration_ms > 0:
            return max(0.0, min(1.0, self._position_ms / self._duration_ms))
        return 0.0

    # ------------------------------------------------------------------
    # Interactive On-Canvas HUD Layout & Painting
    # ------------------------------------------------------------------

    def _unflipped_pos(self, pos):
        """Map item coordinates into unflipped HUD coordinates when flipped horizontally."""
        if self.flip() == -1:
            cx = self.crop.center().x()
            return QtCore.QPointF(2 * cx - pos.x(), pos.y())
        return pos

    def _hud_layout(self):
        """Compute viewport-scaled HUD control rectangles inside self.crop.

        Returns None if the video item is currently zoomed too small on screen
        to fit interactive buttons cleanly.
        """
        u = self.fixed_length_for_viewport(1.0)
        if u <= 0:
            return None

        screen_w = self.crop.width() / u
        screen_h = self.crop.height() / u
        if screen_w < 110 or screen_h < 70:
            return None

        margin = 14.0 * u
        bar_h = 28.0 * u
        bar_rect = QtCore.QRectF(
            self.crop.left() + margin,
            self.crop.bottom() - margin - bar_h,
            self.crop.width() - 2 * margin,
            bar_h,
        )

        btn_w = 24.0 * u
        pad = 4.0 * u
        x = bar_rect.left() + pad
        y = bar_rect.top()
        h = bar_h

        play_rect = QtCore.QRectF(x, y, btn_w, h)
        x += btn_w + 2 * u

        prev_rect = QtCore.QRectF(x, y, 20.0 * u, h)
        x += 20.0 * u + 2 * u

        next_rect = QtCore.QRectF(x, y, 20.0 * u, h)
        x += 20.0 * u + 6 * u

        # Right-hand controls (Mute & Speed)
        right_x = bar_rect.right() - pad
        has_audio = (self._backend == 'qtmultimedia')
        if has_audio and screen_w >= 170:
            right_x -= btn_w
            mute_rect = QtCore.QRectF(right_x, y, btn_w, h)
            right_x -= 4 * u
        else:
            mute_rect = QtCore.QRectF()

        if screen_w >= 210:
            speed_w = 36.0 * u
            right_x -= speed_w
            speed_rect = QtCore.QRectF(right_x, y + 4 * u, speed_w, h - 8 * u)
            right_x -= 6 * u
        else:
            speed_rect = QtCore.QRectF()

        scrub_w = max(12.0 * u, right_x - x)
        scrub_rect = QtCore.QRectF(x, y, scrub_w, h)

        return {
            'u': u,
            'bar': bar_rect,
            'play': play_rect,
            'prev': prev_rect,
            'next': next_rect,
            'scrub': scrub_rect,
            'speed': speed_rect,
            'mute': mute_rect,
            'screen_w': screen_w,
        }

    def paint(self, painter, option, widget):
        # Let BeePixmapItem draw the cropped/grayscale video frame + selection handles
        super().paint(painter, option, widget)

        # Skip overlays during offscreen scene exports (widget is None) or crop mode
        if widget is None or self.crop_mode:
            return

        painter.save()
        painter.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        if self.flip() == -1:
            cx = self.crop.center().x()
            painter.translate(cx, 0)
            painter.scale(-1, 1)
            painter.translate(-cx, 0)

        u = self.fixed_length_for_viewport(1.0)
        if u > 0 and (self.crop.width() / u) >= 60 and (self.crop.height() / u) >= 40:
            self._paint_badge(painter, u)

        if self._hovered or self.isSelected() or self._scrubbing:
            layout = self._hud_layout()
            if layout is not None:
                self._paint_hud(painter, layout)

        painter.restore()

    def _paint_badge(self, painter, u):
        badge_tag = 'GIF' if self._backend == 'qmovie' else 'VIDEO'
        if not self._playing:
            badge_tag += '  ❚❚'
        font = QtGui.QFont('Segoe UI')
        font.setPixelSize(max(1, int(round(10 * u))))
        font.setBold(True)
        painter.setFont(font)

        fm = QtGui.QFontMetricsF(font)
        tw = fm.horizontalAdvance(badge_tag) + 12 * u
        th = 18 * u
        rect = QtCore.QRectF(
            self.crop.left() + 8 * u,
            self.crop.top() + 8 * u,
            tw,
            th,
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QtGui.QColor(18, 20, 24, 185))
        painter.drawRoundedRect(rect, 4 * u, 4 * u)

        painter.setPen(QtGui.QColor(116, 234, 231) if self._playing else QtGui.QColor(215, 215, 220))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, badge_tag)

    def _paint_hud(self, painter, layout):
        u = layout['u']
        bar = layout['bar']

        # Bar background
        painter.setPen(QtGui.QPen(QtGui.QColor(255, 255, 255, 35), max(0.5 * u, 1.0 * u)))
        painter.setBrush(QtGui.QColor(18, 20, 24, 220))
        painter.drawRoundedRect(bar, 7 * u, 7 * u)

        # Play / Pause icon (vector shapes so it renders crisply on every OS font)
        pr = layout['play']
        pcx, pcy = pr.center().x(), pr.center().y()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QtGui.QColor(240, 242, 245))
        if self._playing:
            bw = 2.8 * u
            bh = 9.5 * u
            painter.drawRoundedRect(
                QtCore.QRectF(pcx - 4.5 * u, pcy - bh / 2, bw, bh), 1 * u, 1 * u)
            painter.drawRoundedRect(
                QtCore.QRectF(pcx + 1.7 * u, pcy - bh / 2, bw, bh), 1 * u, 1 * u)
        else:
            tri = QtGui.QPolygonF([
                QtCore.QPointF(pcx - 3.5 * u, pcy - 5.5 * u),
                QtCore.QPointF(pcx - 3.5 * u, pcy + 5.5 * u),
                QtCore.QPointF(pcx + 5.5 * u, pcy),
            ])
            painter.drawPolygon(tri)

        # Frame step buttons (< and >)
        font = QtGui.QFont('Segoe UI')
        font.setPixelSize(max(1, int(round(12 * u))))
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QtGui.QColor(210, 214, 220))
        painter.drawText(layout['prev'], Qt.AlignmentFlag.AlignCenter, '‹')
        painter.drawText(layout['next'], Qt.AlignmentFlag.AlignCenter, '›')

        # Scrubber track
        sr = layout['scrub']
        track_h = 4.5 * u
        track_y = sr.center().y() - track_h / 2
        if layout['screen_w'] >= 270:
            time_w = 64 * u
            track_w = max(10 * u, sr.width() - time_w - 6 * u)
            time_rect = QtCore.QRectF(sr.left() + track_w + 6 * u, sr.top(), time_w, sr.height())
        else:
            track_w = sr.width()
            time_rect = None

        track_rect = QtCore.QRectF(sr.left(), track_y, track_w, track_h)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QtGui.QColor(255, 255, 255, 55))
        painter.drawRoundedRect(track_rect, 2 * u, 2 * u)

        ratio = self.progress_ratio()
        fill_w = track_w * ratio
        if fill_w > 0:
            painter.setBrush(QtGui.QColor(116, 234, 231))
            painter.drawRoundedRect(
                QtCore.QRectF(sr.left(), track_y, fill_w, track_h), 2 * u, 2 * u)

        # Scrubber knob
        knob_x = sr.left() + fill_w
        knob_r = 5.0 * u
        painter.setBrush(QtGui.QColor(255, 255, 255))
        painter.drawEllipse(QtCore.QPointF(knob_x, sr.center().y()), knob_r, knob_r)

        # Time or frame label
        small_font = QtGui.QFont('Segoe UI')
        small_font.setPixelSize(max(1, int(round(9.5 * u))))
        small_font.setBold(True)
        painter.setFont(small_font)

        if time_rect is not None:
            if self._backend == 'qmovie':
                count = max(1, self._movie.frameCount() if self._movie else 1)
                t_label = f'{self._current_frame_idx + 1}/{count}'
            else:
                t_label = f'{_format_time_ms(self._position_ms)}/{_format_time_ms(self._duration_ms)}'
            painter.setPen(QtGui.QColor(190, 195, 202))
            painter.drawText(time_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, t_label)

        # Speed pill
        if not layout['speed'].isEmpty():
            spd_rect = layout['speed']
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QtGui.QColor(255, 255, 255, 35))
            painter.drawRoundedRect(spd_rect, 4 * u, 4 * u)
            painter.setPen(QtGui.QColor(230, 235, 240))
            spd_str = f'{self._speed:g}x'
            painter.drawText(spd_rect, Qt.AlignmentFlag.AlignCenter, spd_str)

        # Mute button (vector speaker + waves / X)
        if not layout['mute'].isEmpty():
            mr = layout['mute']
            mcx, mcy = mr.center().x(), mr.center().y()
            painter.setPen(Qt.PenStyle.NoPen)
            speaker_col = QtGui.QColor(160, 165, 170) if self._muted else QtGui.QColor(116, 234, 231)
            painter.setBrush(speaker_col)
            spk = QtGui.QPolygonF([
                QtCore.QPointF(mcx - 6 * u, mcy - 2.5 * u),
                QtCore.QPointF(mcx - 3 * u, mcy - 2.5 * u),
                QtCore.QPointF(mcx + 0.5 * u, mcy - 5.5 * u),
                QtCore.QPointF(mcx + 0.5 * u, mcy + 5.5 * u),
                QtCore.QPointF(mcx - 3 * u, mcy + 2.5 * u),
                QtCore.QPointF(mcx - 6 * u, mcy + 2.5 * u),
            ])
            painter.drawPolygon(spk)
            pen = QtGui.QPen(speaker_col, max(1.0 * u, 1.4 * u))
            painter.setPen(pen)
            if self._muted:
                painter.drawLine(
                    QtCore.QPointF(mcx + 2.5 * u, mcy - 3 * u),
                    QtCore.QPointF(mcx + 6.5 * u, mcy + 3 * u),
                )
                painter.drawLine(
                    QtCore.QPointF(mcx + 6.5 * u, mcy - 3 * u),
                    QtCore.QPointF(mcx + 2.5 * u, mcy + 3 * u),
                )
            else:
                painter.setBrush(Qt.BrushStyle.NoBrush)
                arc_rect = QtCore.QRectF(mcx - 1 * u, mcy - 4.5 * u, 7 * u, 9 * u)
                painter.drawArc(arc_rect, -55 * 16, 110 * 16)

    # ------------------------------------------------------------------
    # Mouse & Hover Events for HUD Transport Controls
    # ------------------------------------------------------------------

    def _scrub_to_pos(self, unflipped_pos, layout):
        sr = layout['scrub']
        track_w = sr.width()
        if layout['screen_w'] >= 270:
            track_w = max(10 * layout['u'], sr.width() - 70 * layout['u'])
        ratio = (unflipped_pos.x() - sr.left()) / max(1e-6, track_w)
        self.seek_ratio(ratio)

    def hoverEnterEvent(self, event):
        self._hovered = True
        self.update()
        super().hoverEnterEvent(event)

    def hoverMoveEvent(self, event):
        if not self._hovered:
            self._hovered = True
            self.update()
        if not self.crop_mode:
            layout = self._hud_layout()
            if layout is not None:
                upos = self._unflipped_pos(event.pos())
                if layout['bar'].contains(upos):
                    self.set_cursor(Qt.CursorShape.PointingHandCursor)
                    return
        super().hoverMoveEvent(event)

    def hoverLeaveEvent(self, event):
        self._hovered = False
        self.update()
        super().hoverLeaveEvent(event)

    def mousePressEvent(self, event):
        if (not self.crop_mode
                and event.button() == Qt.MouseButton.LeftButton):
            layout = self._hud_layout()
            if layout is not None and (self._hovered or self.isSelected()):
                upos = self._unflipped_pos(event.pos())
                if layout['bar'].contains(upos):
                    if not self.isSelected():
                        if self.scene():
                            self.scene().clearSelection()
                        self.setSelected(True)
                    self.active_mode = self.HUD_MODE
                    if layout['play'].contains(upos):
                        self.toggle_play_pause()
                    elif layout['prev'].contains(upos):
                        self.step_frame(-1)
                    elif layout['next'].contains(upos):
                        self.step_frame(1)
                    elif not layout['mute'].isEmpty() and layout['mute'].contains(upos):
                        self.toggle_mute()
                    elif not layout['speed'].isEmpty() and layout['speed'].contains(upos):
                        self.cycle_speed(1)
                    elif layout['scrub'].contains(upos):
                        self._scrubbing = True
                        self._scrub_to_pos(upos, layout)
                    event.accept()
                    return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.active_mode == self.HUD_MODE:
            if self._scrubbing:
                layout = self._hud_layout()
                if layout is not None:
                    upos = self._unflipped_pos(event.pos())
                    self._scrub_to_pos(upos, layout)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.active_mode == self.HUD_MODE:
            self._scrubbing = False
            self.active_mode = None
            event.accept()
            return
        super().mouseReleaseEvent(event)
