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

MENU_SEPARATOR = 0

menu_structure = [
    'command_palette',
    MENU_SEPARATOR,
    {
        'menu': '&File',
        'items': [
            'new_scene',
            'open',
            {
                'menu': 'Open &Recent',
                'items': '_build_recent_files',
            },
            MENU_SEPARATOR,
            'save',
            'save_as',
            MENU_SEPARATOR,
            'export_scene',
            'export_images',
            'export_selected_images',
            MENU_SEPARATOR,
            'quit',
        ],
    },
    {
        'menu': '&Mode / Window',
        'items': [
            'always_on_top',
            'always_on_bottom',
            'transparent_to_mouse',
            MENU_SEPARATOR,
            'lock_window',
            'lock_canvas',
            MENU_SEPARATOR,
            'preset_dark',
            'preset_light',
            'preset_glass',
            MENU_SEPARATOR,
            'window_opacity_up',
            'window_opacity_down',
            MENU_SEPARATOR,
            'show_titlebar',
            'show_menubar',
            'show_scrollbars',
            'fullscreen',
            'maximize_window',
            'minimize_window',
            'move_window',
        ],
    },
    {
        'menu': '&Canvas && View',
        'items': [
            'fit_scene',
            'fit_selection',
            'reset_zoom',
            MENU_SEPARATOR,
            'pack_all_and_optimize',
            'lock_canvas',
        ],
    },
    {
        'menu': '&Insert',
        'items': [
            'insert_images',
            'insert_text',
        ],
    },
    {
        'menu': '&Edit',
        'items': [
            'undo',
            'redo',
            MENU_SEPARATOR,
            'select_all',
            'deselect_all',
            MENU_SEPARATOR,
            'cut',
            'copy',
            'paste',
            'duplicate',
            'delete',
            MENU_SEPARATOR,
            'raise_to_top',
            'lower_to_bottom',
        ],
    },
    {
        'menu': '&Align && Pack',
        'items': [
            'arrange_optimal',
            'pack_all_and_optimize',
            'arrange_horizontal',
            'arrange_vertical',
            'arrange_square',
            MENU_SEPARATOR,
            'align_left',
            'align_right',
            'align_top',
            'align_bottom',
            MENU_SEPARATOR,
            'normalize_size',
            'normalize_height',
            'normalize_width',
        ],
    },
    {
        'menu': '&Images && Transform',
        'items': [
            'crop',
            'flip_horizontally',
            'flip_vertically',
            MENU_SEPARATOR,
            'grayscale',
            'bilinear_sampling',
            'change_opacity',
            MENU_SEPARATOR,
            'sample_color',
            'show_color_gamut',
            MENU_SEPARATOR,
            'reset_scale',
            'reset_rotation',
            'reset_flip',
            'reset_crop',
            'reset_transforms',
        ],
    },
    {
        'menu': 'Vi&deo',
        'items': [
            'video_play_pause',
            'video_prev_frame',
            'video_next_frame',
            MENU_SEPARATOR,
            'video_mute',
            'video_speed_down',
            'video_speed_up',
            MENU_SEPARATOR,
            'video_play_all',
            'video_pause_all',
        ],
    },
    {
        'menu': '&Settings',
        'items': [
            'settings',
            'keyboard_settings',
            'open_settings_dir',
        ],
    },
    {
        'menu': '&Help',
        'items': [
            'help',
            'about',
            'debuglog',
        ],
    },
]
