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

from functools import partial
import logging

from PyQt6 import QtGui, QtWidgets
from PyQt6.QtCore import Qt

from beeref import constants
from beeref.config import BeeSettings, settings_events


logger = logging.getLogger(__name__)


class GroupBase(QtWidgets.QGroupBox):
    TITLE = None
    HELPTEXT = None
    KEY = None

    def __init__(self):
        super().__init__()
        self.settings = BeeSettings()
        self.update_title()
        self.layout = QtWidgets.QVBoxLayout()
        self.setLayout(self.layout)
        settings_events.restore_defaults.connect(self.on_restore_defaults)

        if self.HELPTEXT:
            helptxt = QtWidgets.QLabel(self.HELPTEXT)
            helptxt.setWordWrap(True)
            self.layout.addWidget(helptxt)

    def update_title(self):
        title = [self.TITLE]
        if self.settings.value_changed(self.KEY):
            title.append(constants.CHANGED_SYMBOL)
        self.setTitle(' '.join(title))

    def on_value_changed(self, value):
        if self.ignore_value_changed:
            return

        value = self.convert_value_from_qt(value)
        if value != self.settings.valueOrDefault(self.KEY):
            logger.debug(f'Setting {self.KEY} changed to: {value}')
            self.settings.setValue(self.KEY, value)
            self.update_title()

    def convert_value_from_qt(self, value):
        return value

    def on_restore_defaults(self):
        new_value = self.settings.valueOrDefault(self.KEY)
        self.ignore_value_changed = True
        self.set_value(new_value)
        self.ignore_value_changed = False
        self.update_title()


class RadioGroup(GroupBase):
    OPTIONS = None

    def __init__(self):
        super().__init__()

        self.ignore_value_changed = True
        self.buttons = {}
        for (value, label, helptext) in self.OPTIONS:
            btn = QtWidgets.QRadioButton(label)
            self.buttons[value] = btn
            btn.setToolTip(helptext)
            btn.toggled.connect(partial(self.on_value_changed, value=value))
            if value == self.settings.valueOrDefault(self.KEY):
                btn.setChecked(True)
            self.layout.addWidget(btn)

        self.ignore_value_changed = False
        self.layout.addStretch(100)

    def set_value(self, value):
        for old_value, btn in self.buttons.items():
            btn.setChecked(old_value == value)


class IntegerGroup(GroupBase):
    MIN = None
    MAX = None

    def __init__(self):
        super().__init__()
        self.input = QtWidgets.QSpinBox()
        self.input.setRange(self.MIN, self.MAX)
        self.set_value(self.settings.valueOrDefault(self.KEY))
        self.input.valueChanged.connect(self.on_value_changed)
        self.layout.addWidget(self.input)
        self.layout.addStretch(100)
        self.ignore_value_changed = False

    def set_value(self, value):
        self.input.setValue(value)


class SingleCheckboxGroup(GroupBase):
    LABEL = None

    def __init__(self):
        super().__init__()
        self.input = QtWidgets.QCheckBox(self.LABEL)
        self.set_value(self.settings.valueOrDefault(self.KEY))
        self.input.checkStateChanged.connect(self.on_value_changed)
        self.layout.addWidget(self.input)
        self.layout.addStretch(100)
        self.ignore_value_changed = False

    def set_value(self, value):
        self.input.setChecked(value)

    def convert_value_from_qt(self, value):
        return value == Qt.CheckState.Checked


class ArrangeDefaultWidget(RadioGroup):
    TITLE = 'Default Arrange Method:'
    HELPTEXT = ('How images are arranged when inserted in batch')
    KEY = 'Items/arrange_default'
    OPTIONS = (
        ('optimal', 'Optimal', 'Arrange Optimal'),
        ('horizontal', 'Horizontal (by filename)',
         'Arrange Horizontal (by filename)'),
        ('vertical', 'Vertical (by filename)',
         'Arrange Vertical (by filename)'),
        ('square', 'Square (by filename)', 'Arrannge Square (by filename)'))


class ImageStorageFormatWidget(RadioGroup):
    TITLE = 'Image Storage Format:'
    HELPTEXT = ('How images are stored inside bee files.'
                ' Changes will only take effect on newly saved images.')
    KEY = 'Items/image_storage_format'
    OPTIONS = (
        ('best', 'Best Guess',
         ('Small images and images with alpha channel are stored as png,'
          ' everything else as jpg')),
        ('png', 'Always PNG', 'Lossless, but large bee file'),
        ('jpg', 'Always JPG',
         'Small bee file, but lossy and no transparency support'))


class ArrangeGapWidget(IntegerGroup):
    TITLE = 'Arrange Gap:'
    HELPTEXT = ('The gap between images when using arrange actions.')
    KEY = 'Items/arrange_gap'
    MIN = 0
    MAX = 200


class AllocationLimitWidget(IntegerGroup):
    TITLE = 'Maximum Image Size:'
    HELPTEXT = ('The maximum image size that can be loaded (in megabytes). '
                'Set to 0 for no limitation.')
    KEY = 'Items/image_allocation_limit'
    MIN = 0
    MAX = 10000


class ConfirmCloseUnsavedWidget(SingleCheckboxGroup):
    TITLE = 'Confirm when closing an unsaved file:'
    HELPTEXT = (
        f'When about to close an unsaved file, should {constants.APPNAME} ask '
        'for confirmation?')
    LABEL = 'Confirm when closing'
    KEY = 'Save/confirm_close_unsaved'


class VideoAutoplayWidget(SingleCheckboxGroup):
    TITLE = 'Autoplay Videos:'
    HELPTEXT = (
        'Automatically start playback when videos or animated GIFs are '
        'dropped, inserted, or opened. When unchecked, videos load paused '
        'on their first frame until you press Play.')
    LABEL = 'Autoplay videos on drop / open'
    KEY = 'Videos/autoplay'


class VideoMuteDefaultWidget(SingleCheckboxGroup):
    TITLE = 'Default Audio:'
    HELPTEXT = 'Start newly added videos muted so audio only plays when unmuted.'
    LABEL = 'Mute videos by default'
    KEY = 'Videos/mute_by_default'


class VideoLoopDefaultWidget(SingleCheckboxGroup):
    TITLE = 'Loop Playback:'
    HELPTEXT = 'Loop videos continuously when they reach the end.'
    LABEL = 'Loop videos by default'
    KEY = 'Videos/loop_by_default'


class VideoPauseOffscreenWidget(SingleCheckboxGroup):
    TITLE = 'Offscreen Performance Saver:'
    HELPTEXT = (
        'Automatically suspend decoding for muted videos panned outside '
        'the viewport or when the window is minimized.')
    LABEL = 'Auto-pause offscreen & minimized videos'
    KEY = 'Videos/pause_offscreen'


class VideoMaxSimultaneousWidget(IntegerGroup):
    TITLE = 'Max Simultaneous Playing Videos:'
    HELPTEXT = (
        'Maximum number of videos decoding concurrently (selected and '
        'largest visible videos take priority).')
    KEY = 'Videos/max_simultaneous'
    MIN = 1
    MAX = 32


class VideoCopyToBoardFolderWidget(SingleCheckboxGroup):
    TITLE = 'Save Videos With Board:'
    HELPTEXT = (
        'Copy video files into the same folder as your saved .devref / .pur '
        'board file so video references are never lost.')
    LABEL = 'Copy videos into board folder on save'
    KEY = 'Videos/copy_to_board_folder'


class RightClickDragMoveWidget(SingleCheckboxGroup):
    TITLE = 'PureRef Window Dragging:'
    HELPTEXT = (
        'Hold Right-Click and drag anywhere on the window to move it '
        '(a quick Right-Click still opens the context menu).')
    LABEL = 'Right-click + drag moves window'
    KEY = 'Window/right_click_drag_move'


class ShowTitleBarStartupWidget(SingleCheckboxGroup):
    TITLE = 'Window Frame / Title Bar:'
    HELPTEXT = (
        'Uncheck for PureRef-style borderless floating window (resizable from '
        'all 8 edges; toggle anytime with Ctrl+B).')
    LABEL = 'Show window title bar'
    KEY = 'View/show_titlebar'


class BilinearSamplingWidget(SingleCheckboxGroup):
    TITLE = 'Image Filtering (Alt+T):'
    HELPTEXT = (
        'Smooth bilinear filtering when zoomed out. Uncheck for crisp '
        'nearest-neighbor pixel-art sampling.')
    LABEL = 'Enable smooth bilinear sampling'
    KEY = 'Items/bilinear_sampling'


class WindowOpacityWidget(IntegerGroup):
    TITLE = 'Window Opacity (%):'
    HELPTEXT = 'Overall window opacity (15% – 100%, or Ctrl+= / Ctrl+-).'
    KEY = 'View/window_opacity'
    MIN = 15
    MAX = 100


class ThemePresetWidget(RadioGroup):
    TITLE = 'PureRef Theme Preset:'
    HELPTEXT = 'Switch presets anytime with Alt+1 (Dark), Alt+2 (Light), Alt+3 (Glass).'
    KEY = 'View/theme_preset'
    OPTIONS = (
        ('dark', 'Dark (PureRef Default — Alt+1)', 'Classic dark charcoal canvas'),
        ('light', 'Light (Alt+2)', 'Light neutral studio canvas'),
        ('glass', 'Glass Overlay (Alt+3)', 'Translucent floating reference board'),
    )


class CanvasColorWidget(QtWidgets.QGroupBox):
    """Custom canvas background color picker matching PureRef Appearance."""

    def __init__(self, view=None):
        super().__init__('Canvas Background Color:')
        self.view = view
        self.settings = BeeSettings()
        layout = QtWidgets.QVBoxLayout()
        self.setLayout(layout)
        layout.addWidget(QtWidgets.QLabel('Custom canvas background hex color:'))

        row = QtWidgets.QHBoxLayout()
        self.swatch = QtWidgets.QLabel()
        self.swatch.setFixedSize(28, 24)
        self.btn = QtWidgets.QPushButton('Choose Canvas Color...')
        self.btn.clicked.connect(self.on_pick_color)
        row.addWidget(self.swatch)
        row.addWidget(self.btn)
        row.addStretch(1)
        layout.addLayout(row)
        layout.addStretch(100)
        self._refresh_swatch()
        settings_events.restore_defaults.connect(self._refresh_swatch)

    def _refresh_swatch(self):
        hex_col = self.settings.valueOrDefault('View/canvas_color')
        self.swatch.setStyleSheet(
            f'background-color: {hex_col}; border: 1px solid #888; border-radius: 3px;'
        )
        self.btn.setText(f'Color: {hex_col}')

    def on_pick_color(self):
        cur = QtGui.QColor(self.settings.valueOrDefault('View/canvas_color'))
        chosen = QtWidgets.QColorDialog.getColor(cur, self, 'Select Canvas Color')
        if chosen.isValid():
            hex_col = chosen.name()
            self.settings.setValue('View/canvas_color', hex_col)
            self._refresh_swatch()
            if self.view is not None and hasattr(self.view, 'apply_appearance_settings'):
                self.view.apply_appearance_settings(use_custom_color=True)


class SettingsDialog(QtWidgets.QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(f'{constants.APPNAME} Settings')
        tabs = QtWidgets.QTabWidget()

        # PureRef Window & Appearance (First Tab!)
        appearance = QtWidgets.QWidget()
        app_layout = QtWidgets.QGridLayout()
        appearance.setLayout(app_layout)
        theme_w = ThemePresetWidget()
        opacity_w = WindowOpacityWidget()
        titlebar_w = ShowTitleBarStartupWidget()
        rmb_w = RightClickDragMoveWidget()
        bilinear_w = BilinearSamplingWidget()
        color_w = CanvasColorWidget(view=parent)
        if hasattr(parent, 'apply_appearance_settings'):
            for w in (theme_w, opacity_w, titlebar_w, bilinear_w):
                if hasattr(w, 'buttons'):
                    for b in w.buttons.values():
                        b.toggled.connect(lambda _: parent.apply_appearance_settings())
                elif hasattr(w, 'input'):
                    if isinstance(w.input, QtWidgets.QSpinBox):
                        w.input.valueChanged.connect(lambda _: parent.apply_appearance_settings())
                    elif isinstance(w.input, QtWidgets.QCheckBox):
                        w.input.checkStateChanged.connect(lambda _: parent.apply_appearance_settings())
        app_layout.addWidget(theme_w, 0, 0)
        app_layout.addWidget(color_w, 0, 1)
        app_layout.addWidget(opacity_w, 1, 0)
        app_layout.addWidget(rmb_w, 1, 1)
        app_layout.addWidget(titlebar_w, 2, 0)
        app_layout.addWidget(bilinear_w, 2, 1)
        tabs.addTab(appearance, '&Window && Appearance')

        # Videos & Playback
        videos = QtWidgets.QWidget()
        videos_layout = QtWidgets.QGridLayout()
        videos.setLayout(videos_layout)
        videos_layout.addWidget(VideoAutoplayWidget(), 0, 0)
        videos_layout.addWidget(VideoMuteDefaultWidget(), 0, 1)
        videos_layout.addWidget(VideoLoopDefaultWidget(), 1, 0)
        videos_layout.addWidget(VideoCopyToBoardFolderWidget(), 1, 1)
        videos_layout.addWidget(VideoPauseOffscreenWidget(), 2, 0)
        videos_layout.addWidget(VideoMaxSimultaneousWidget(), 2, 1)
        tabs.addTab(videos, '&Videos')

        # Images & Items
        items = QtWidgets.QWidget()
        items_layout = QtWidgets.QGridLayout()
        items.setLayout(items_layout)
        items_layout.addWidget(ImageStorageFormatWidget(), 0, 0)
        items_layout.addWidget(AllocationLimitWidget(), 0, 1)
        items_layout.addWidget(ArrangeGapWidget(), 1, 0)
        items_layout.addWidget(ArrangeDefaultWidget(), 1, 1)
        tabs.addTab(items, '&Images && Items')

        # Miscellaneous
        misc = QtWidgets.QWidget()
        misc_layout = QtWidgets.QGridLayout()
        misc.setLayout(misc_layout)
        misc_layout.addWidget(ConfirmCloseUnsavedWidget(), 0, 0)
        tabs.addTab(misc, '&Miscellaneous')

        layout = QtWidgets.QVBoxLayout()
        self.setLayout(layout)
        layout.addWidget(tabs)

        # Bottom row of buttons
        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        reset_btn = QtWidgets.QPushButton('&Restore Defaults')
        reset_btn.setAutoDefault(False)
        reset_btn.clicked.connect(self.on_restore_defaults)
        buttons.addButton(reset_btn,
                          QtWidgets.QDialogButtonBox.ButtonRole.ActionRole)

        layout.addWidget(buttons)
        self.show()

    def on_restore_defaults(self, *args, **kwargs):
        reply = QtWidgets.QMessageBox.question(
            self,
            'Restore defaults?',
            'Do you want to restore all settings to their default values?')

        if reply == QtWidgets.QMessageBox.StandardButton.Yes:
            BeeSettings().restore_defaults()
