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

APPNAME = 'DevRef'
APPNAME_FULL = f'{APPNAME} — Reference Image & Video Board'
VERSION = '0.6.0'
WEBSITE = 'https://github.com/goldwerks/DevRef'
COPYRIGHT = (
    'Copyright © 2026 Dmitriy Golovinov<br/>'
    'Forked from BeeRef (Copyright © 2021-2024 Rebecca Breu)'
)

CHANGED_SYMBOL = '✎'

THEME_PRESETS = {
    'dark': {
        'canvas': (40, 40, 40),
        'text': (220, 220, 220),
        'border': '#383838',
        'opacity': 100,
    },
    'light': {
        'canvas': (225, 225, 225),
        'text': (30, 30, 30),
        'border': '#a8a8a8',
        'opacity': 100,
    },
    'glass': {
        'canvas': (28, 30, 34),
        'text': (235, 235, 240),
        'border': '#53a7a5',
        'opacity': 78,
    },
}

COLORS = {
    # Qt:
    'Active:Base': (45, 45, 48),
    'Active:AlternateBase': (55, 55, 58),
    'Active:Window': (32, 32, 35),
    'Active:Button': (38, 38, 42),
    'Active:Text': (215, 215, 218),
    'Active:HighlightedText': (255, 255, 255),
    'Active:WindowText': (215, 215, 218),
    'Active:ButtonText': (215, 215, 218),
    'Active:Highlight': (83, 167, 165),
    'Active:Link': (90, 181, 179),

    'Disabled:Base': (35, 35, 38),
    'Disabled:Window': (32, 32, 35, 50),
    'Disabled:WindowText': (120, 120, 120),
    'Disabled:Light': (0, 0, 0, 0),
    'Disabled:Text': (135, 135, 138),

    # PureRef-matched dark charcoal canvas (#282828):
    'Scene:Selection': (116, 234, 231),
    'Scene:Canvas': (40, 40, 40),
    'Scene:Text': (220, 220, 220),
}
