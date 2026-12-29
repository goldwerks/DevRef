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

from functools import cached_property
import logging

from PyQt6 import QtGui

from beeref.actions.menu_structure import menu_structure
from beeref.config import KeyboardSettings, settings_events
from beeref.utils import ActionList


logger = logging.getLogger(__name__)


class Action:
    SETTINGS_GROUP = 'Actions'

    def __init__(self, id, text, callback=None, shortcuts=None,
                 checkable=False, checked=False, group=None, settings=None,
                 enabled=True, menu_item=None, menu_id=None):
        self.id = id
        self.text = text
        self.callback = callback
        self.shortcuts = shortcuts or []
        self.checkable = checkable
        self.checked = checked
        self.group = group
        self.settings = settings
        self.enabled = enabled
        self.menu_item = menu_item
        self.menu_id = menu_id
        self.qaction = None
        self.kb_settings = KeyboardSettings()
        settings_events.restore_keyboard_defaults.connect(
            self.on_restore_defaults)

    def __eq__(self, other):
        return self.id == other.id

    def __str__(self):
        return self.id

    def on_restore_defaults(self):
        if self.qaction:
            self.qaction.setShortcuts(self.get_shortcuts())

    @cached_property
    def menu_path(self):
        path = []

        def _get_path(menu_item):
            if not isinstance(menu_item, dict):
                return False
            if isinstance(menu_item['items'], list):
                for item in menu_item['items']:
                    if item == self.id:
                        path.append(menu_item['menu'])
                        return True
                    if isinstance(item, dict):
                        if _get_path(item):
                            path.append(menu_item['menu'])
                            return True
            elif menu_item['items'] == self.menu_id:
                path.append(menu_item['menu'])
                return True

        for menu_item in menu_structure:
            if _get_path(menu_item):
                break

        return path[::-1]

    def get_shortcuts(self):
        return self.kb_settings.get_list(
            self.SETTINGS_GROUP, self.id, self.shortcuts)

    def set_shortcuts(self, value):
        logger.debug(f'Setting shortcut "{self.id}" to: {value}')
        self.kb_settings.set_list(
            self.SETTINGS_GROUP, self.id, value, self.shortcuts)
        if self.qaction:
            self.qaction.setShortcuts(value)

    def get_qkeysequence(self, index):
        """Current shortcuts as QKeySequence"""
        try:
            return QtGui.QKeySequence(self.get_shortcuts()[index])
        except IndexError:
            return QtGui.QKeySequence()

    def shortcuts_changed(self):
        """Whether shortcuts have changed from their defaults."""
        return self.get_shortcuts() != self.shortcuts

    def get_default_shortcut(self, index):
        try:
            return self.shortcuts[index]
        except IndexError:
            return None


# PureRef-aligned default keymap for DevRef
actions = ActionList([
    # --- Command Palette ---
    Action(
        id='command_palette',
        text='&Command Palette...',
        shortcuts=['Ctrl+Shift+P'],
        callback='on_action_command_palette',
    ),

    # --- File & Board ---
    Action(
        id='new_scene',
        text='&New Scene',
        shortcuts=['Ctrl+K'],
        callback='on_action_new_scene',
    ),
    Action(
        id='open',
        text='&Open Scene / Board...',
        shortcuts=['Ctrl+L'],
        callback='on_action_open',
    ),
    Action(
        id='save',
        text='&Save',
        shortcuts=['Ctrl+S'],
        callback='on_action_save',
        group='active_when_items_in_scene',
    ),
    Action(
        id='save_as',
        text='Save &As...',
        shortcuts=['Ctrl+Shift+S'],
        callback='on_action_save_as',
        group='active_when_items_in_scene',
    ),
    Action(
        id='export_scene',
        text='E&xport Scene...',
        shortcuts=['Ctrl+E', 'Ctrl+Shift+E'],
        callback='on_action_export_scene',
        group='active_when_items_in_scene',
    ),
    Action(
        id='export_images',
        text='Export &All Images...',
        shortcuts=['Ctrl+Alt+I'],
        callback='on_action_export_images',
        group='active_when_items_in_scene',
    ),
    Action(
        id='export_selected_images',
        text='Export &Selected Images...',
        shortcuts=['Ctrl+Shift+I'],
        callback='on_action_export_selected_images',
        group='active_when_selection',
    ),
    Action(
        id='quit',
        text='&Close / Quit',
        shortcuts=['Ctrl+Q'],
        callback='on_action_quit',
    ),

    # --- Insert ---
    Action(
        id='insert_images',
        text='&Images / Videos...',
        shortcuts=['Ctrl+I'],
        callback='on_action_insert_images',
    ),
    Action(
        id='insert_text',
        text='New &Note',
        shortcuts=['Ctrl+N'],
        callback='on_action_insert_text',
    ),

    # --- Edit & Selection ---
    Action(
        id='undo',
        text='&Undo',
        shortcuts=['Ctrl+Z'],
        callback='on_action_undo',
        group='active_when_can_undo',
    ),
    Action(
        id='redo',
        text='&Redo',
        shortcuts=['Ctrl+Shift+Z', 'Ctrl+Y'],
        callback='on_action_redo',
        group='active_when_can_redo',
    ),
    Action(
        id='copy',
        text='&Copy',
        shortcuts=['Ctrl+C'],
        callback='on_action_copy',
        group='active_when_selection',
    ),
    Action(
        id='cut',
        text='Cu&t',
        shortcuts=['Ctrl+X'],
        callback='on_action_cut',
        group='active_when_selection',
    ),
    Action(
        id='paste',
        text='&Paste',
        shortcuts=['Ctrl+V'],
        callback='on_action_paste',
    ),
    Action(
        id='duplicate',
        text='&Duplicate',
        shortcuts=['Ctrl+D'],
        callback='on_action_duplicate',
        group='active_when_selection',
    ),
    Action(
        id='delete',
        text='&Delete',
        shortcuts=['Del', 'Backspace'],
        callback='on_action_delete_items',
        group='active_when_selection',
    ),
    Action(
        id='select_all',
        text='&Select All',
        shortcuts=['Ctrl+A'],
        callback='on_action_select_all',
    ),
    Action(
        id='deselect_all',
        text='&Clear Selection',
        shortcuts=['Esc'],
        callback='on_action_deselect_all',
    ),
    Action(
        id='raise_to_top',
        text='&Raise to Top',
        shortcuts=['PgUp'],
        callback='on_action_raise_to_top',
        group='active_when_selection',
    ),
    Action(
        id='lower_to_bottom',
        text='Lower to &Bottom',
        shortcuts=['PgDown'],
        callback='on_action_lower_to_bottom',
        group='active_when_selection',
    ),

    # --- Canvas, Align, Pack & Normalize ---
    Action(
        id='fit_scene',
        text='&Optimize / Fit Canvas',
        shortcuts=['Ctrl+O', '1'],
        callback='on_action_fit_scene',
    ),
    Action(
        id='fit_selection',
        text='&Focus Selection',
        shortcuts=['Shift+Z', '2'],
        callback='on_action_fit_selection',
        group='active_when_selection',
    ),
    Action(
        id='reset_zoom',
        text='Reset Camera &Zoom (100%)',
        shortcuts=['Ctrl+Shift+G', '0'],
        callback='on_action_reset_zoom',
    ),
    Action(
        id='lock_canvas',
        text='&Lock Canvas',
        shortcuts=['Ctrl+R'],
        checkable=True,
        callback='on_action_lock_canvas',
    ),
    Action(
        id='pack_all_and_optimize',
        text='&Pack All && Optimize',
        shortcuts=['Ctrl+Alt+P'],
        callback='on_action_pack_all_and_optimize',
        group='active_when_items_in_scene',
    ),
    Action(
        id='arrange_optimal',
        text='Arrange &Optimal (Pack)',
        shortcuts=['Ctrl+P', 'Shift+O'],
        callback='on_action_arrange_optimal',
        group='active_when_selection',
    ),
    Action(
        id='arrange_horizontal',
        text='Arrange by &Name (Horizontal)',
        shortcuts=['Ctrl+Alt+N'],
        callback='on_action_arrange_horizontal',
        group='active_when_selection',
    ),
    Action(
        id='arrange_vertical',
        text='Arrange &Vertical (by Name)',
        shortcuts=['Ctrl+Alt+V'],
        callback='on_action_arrange_vertical',
        group='active_when_selection',
    ),
    Action(
        id='arrange_square',
        text='Arrange &Square Grid',
        shortcuts=['Ctrl+Alt+G'],
        callback='on_action_arrange_square',
        group='active_when_selection',
    ),
    Action(
        id='align_left',
        text='Align &Left',
        shortcuts=['Ctrl+Left'],
        callback='on_action_align_left',
        group='active_when_selection',
    ),
    Action(
        id='align_right',
        text='Align &Right',
        shortcuts=['Ctrl+Right'],
        callback='on_action_align_right',
        group='active_when_selection',
    ),
    Action(
        id='align_top',
        text='Align &Top',
        shortcuts=['Ctrl+Up'],
        callback='on_action_align_top',
        group='active_when_selection',
    ),
    Action(
        id='align_bottom',
        text='Align &Bottom',
        shortcuts=['Ctrl+Down'],
        callback='on_action_align_bottom',
        group='active_when_selection',
    ),
    Action(
        id='normalize_size',
        text='Normalize &Size',
        shortcuts=['Ctrl+Alt+Up', 'Shift+S'],
        callback='on_action_normalize_size',
        group='active_when_selection',
    ),
    Action(
        id='normalize_height',
        text='Normalize &Height',
        shortcuts=['Ctrl+Alt+Down', 'Shift+H'],
        callback='on_action_normalize_height',
        group='active_when_selection',
    ),
    Action(
        id='normalize_width',
        text='Normalize &Width',
        shortcuts=['Shift+W'],
        callback='on_action_normalize_width',
        group='active_when_selection',
    ),

    # --- Transform & Image Adjustments ---
    Action(
        id='crop',
        text='&Crop',
        shortcuts=['C', 'Ctrl+Alt+Shift+C'],
        callback='on_action_crop',
        group='active_when_single_image',
    ),
    Action(
        id='reset_crop',
        text='Reset Cro&pping',
        shortcuts=['Ctrl+Shift+C'],
        callback='on_action_reset_crop',
        group='active_when_selection',
    ),
    Action(
        id='flip_horizontally',
        text='Flip &Horizontally',
        shortcuts=['Alt+H', 'H'],
        callback='on_action_flip_horizontally',
        group='active_when_selection',
    ),
    Action(
        id='flip_vertically',
        text='Flip &Vertically',
        shortcuts=['Alt+V', 'V'],
        callback='on_action_flip_vertically',
        group='active_when_selection',
    ),
    Action(
        id='reset_scale',
        text='Reset &Scale',
        callback='on_action_reset_scale',
        group='active_when_selection',
    ),
    Action(
        id='reset_rotation',
        text='Reset &Rotation',
        callback='on_action_reset_rotation',
        group='active_when_selection',
    ),
    Action(
        id='reset_flip',
        text='Reset &Flip',
        callback='on_action_reset_flip',
        group='active_when_selection',
    ),
    Action(
        id='reset_transforms',
        text='Reset &Transform',
        shortcuts=['Ctrl+Shift+T', 'Alt+R'],
        callback='on_action_reset_transforms',
        group='active_when_selection',
    ),
    Action(
        id='change_opacity',
        text='Change Item &Opacity...',
        callback='on_action_change_opacity',
        group='active_when_selection',
    ),
    Action(
        id='grayscale',
        text='Toggle &Grayscale',
        shortcuts=['Alt+G', 'G'],
        checkable=True,
        callback='on_action_grayscale',
        group='active_when_selection',
    ),
    Action(
        id='bilinear_sampling',
        text='&Bilinear Sampling (Smooth)',
        shortcuts=['Alt+T'],
        checkable=True,
        checked=True,
        settings='Items/bilinear_sampling',
        callback='on_action_bilinear_sampling',
    ),
    Action(
        id='show_color_gamut',
        text='Show &Color Gamut',
        callback='on_action_show_color_gamut',
        group='active_when_single_image',
    ),
    Action(
        id='sample_color',
        text='&Sample Color (Eyedropper)',
        shortcuts=['S', 'Alt+S'],
        callback='on_action_sample_color',
        group='active_when_items_in_scene',
    ),

    # --- PureRef Window & Mode Controls ---
    Action(
        id='always_on_top',
        text='&Always On Top',
        shortcuts=['Ctrl+Shift+A'],
        checkable=True,
        callback='on_action_always_on_top',
    ),
    Action(
        id='always_on_bottom',
        text='Always On &Bottom',
        shortcuts=['Ctrl+Shift+B'],
        checkable=True,
        callback='on_action_always_on_bottom',
    ),
    Action(
        id='transparent_to_mouse',
        text='&Transparent to Mouse (Click-Through)',
        shortcuts=['Ctrl+T'],
        checkable=True,
        callback='on_action_transparent_to_mouse',
    ),
    Action(
        id='lock_window',
        text='&Lock Window Position/Size',
        shortcuts=['Ctrl+W'],
        checkable=True,
        callback='on_action_lock_window',
    ),
    Action(
        id='minimize_window',
        text='Mi&nimize Window',
        shortcuts=['Ctrl+M'],
        callback='on_action_minimize_window',
    ),
    Action(
        id='maximize_window',
        text='Ma&ximize / Restore',
        shortcuts=['Ctrl+F'],
        callback='on_action_maximize_window',
    ),
    Action(
        id='fullscreen',
        text='&Fullscreen',
        shortcuts=['F11'],
        checkable=True,
        callback='on_action_fullscreen',
    ),
    Action(
        id='show_titlebar',
        text='Show &Title Bar',
        shortcuts=['Ctrl+B'],
        checkable=True,
        checked=False,
        callback='on_action_show_titlebar',
    ),
    Action(
        id='show_menubar',
        text='Show &Menu Bar',
        checkable=True,
        settings='View/show_menubar',
        callback='on_action_show_menubar',
    ),
    Action(
        id='show_scrollbars',
        text='Show &Scrollbars',
        checkable=True,
        settings='View/show_scrollbars',
        callback='on_action_show_scrollbars',
    ),
    Action(
        id='move_window',
        text='Move &Window Mode',
        callback='on_action_move_window',
    ),
    Action(
        id='window_opacity_up',
        text='&Increase Window Opacity',
        shortcuts=['Ctrl+=', 'Ctrl++'],
        callback='on_action_window_opacity_up',
    ),
    Action(
        id='window_opacity_down',
        text='&Decrease Window Opacity',
        shortcuts=['Ctrl+-'],
        callback='on_action_window_opacity_down',
    ),
    Action(
        id='preset_dark',
        text='Preset: &Dark',
        shortcuts=['Alt+1'],
        callback='on_action_preset_dark',
    ),
    Action(
        id='preset_light',
        text='Preset: &Light',
        shortcuts=['Alt+2'],
        callback='on_action_preset_light',
    ),
    Action(
        id='preset_glass',
        text='Preset: &Glass (Overlay)',
        shortcuts=['Alt+3'],
        callback='on_action_preset_glass',
    ),

    # --- Video Playback ---
    Action(
        id='video_play_pause',
        text='&Play / Pause',
        shortcuts=[],  # Handled seamlessly with Spacebar (supports both tap Play/Pause & Space+Drag pan!)
        callback='on_action_video_play_pause',
        group='active_when_video',
    ),
    Action(
        id='video_prev_frame',
        text='Pre&vious Frame',
        shortcuts=[','],
        callback='on_action_video_prev_frame',
        group='active_when_video',
    ),
    Action(
        id='video_next_frame',
        text='&Next Frame',
        shortcuts=['.'],
        callback='on_action_video_next_frame',
        group='active_when_video',
    ),
    Action(
        id='video_mute',
        text='&Mute / Unmute Audio',
        shortcuts=['M'],
        callback='on_action_video_mute',
        group='active_when_video',
    ),
    Action(
        id='video_speed_down',
        text='&Slower Playback',
        shortcuts=['['],
        callback='on_action_video_speed_down',
        group='active_when_video',
    ),
    Action(
        id='video_speed_up',
        text='&Faster Playback',
        shortcuts=[']'],
        callback='on_action_video_speed_up',
        group='active_when_video',
    ),
    Action(
        id='video_play_all',
        text='Play &All Videos in Scene',
        callback='on_action_video_play_all',
        group='active_when_items_in_scene',
    ),
    Action(
        id='video_pause_all',
        text='Pa&use All Videos in Scene',
        callback='on_action_video_pause_all',
        group='active_when_items_in_scene',
    ),

    # --- Settings & Help ---
    Action(
        id='settings',
        text='&Settings / Preferences...',
        shortcuts=['Ctrl+U', 'Ctrl+,'],
        callback='on_action_settings',
    ),
    Action(
        id='keyboard_settings',
        text='&Keyboard && Mouse...',
        shortcuts=['Ctrl+Shift+U'],
        callback='on_action_keyboard_settings',
    ),
    Action(
        id='open_settings_dir',
        text='&Open Settings Folder',
        callback='on_action_open_settings_dir',
    ),
    Action(
        id='help',
        text='&Help && Controls',
        shortcuts=['F1'],
        callback='on_action_help',
    ),
    Action(
        id='about',
        text='&About',
        callback='on_action_about',
    ),
    Action(
        id='debuglog',
        text='Show &Debug Log',
        callback='on_action_debuglog',
    ),
])
