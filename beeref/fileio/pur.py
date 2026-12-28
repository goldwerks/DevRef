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

"""Read and write PureRef (.pur) reference board files in DevRef.

Supports:
* PureRef 1.x (.pur v1.10 / v1.11): Full native binary reading & writing
  (embedded PNGs, scene coordinates, z-layers, scale, rotation, horizontal
  flip, crop rectangles, text notes, and linked DevRef video sources).
* PureRef 2.x (.pur v2.0 / v2.1+):
  - Lossless extraction of all embedded images/GIFs via PureRef 2.x's built-in
    headless CLI (`PureRef -c "load;..." -c "exportImages;..." -c "exit"`) when
    PureRef is installed locally.
  - Pure-Python binary/media stream fallback extractor when PureRef is not
    installed.
  - Saving edited boards back to `.pur` in PureRef-compatible binary format
    (verified compatible with PureRef 2.1.x and PureRef 1.11).
"""

import colorsys
import hashlib
import logging
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

from PyQt6 import QtCore, QtGui
import rpack

from beeref.fileio.errors import BeeFileIOError
from beeref.fileio.image import load_image
from beeref.items import BeePixmapItem, BeeTextItem
from beeref.video import (
    BeeVideoItem,
    is_playable_media,
    sync_scene_videos_to_board_dir,
)

logger = logging.getLogger(__name__)

GRAPHICS_IMAGE_ITEM_LEN = 34  # len("GraphicsImageItem".encode("utf-16-be"))
GRAPHICS_TEXT_ITEM_LEN = 32   # len("GraphicsTextItem".encode("utf-16-be"))

PNG_HEAD = b'\x89PNG\r\n\x1a\n'
PNG_FOOT = b'\x00\x00\x00\x00IEND\xaeB`\x82'
PNG_IEND_SHORT = b'IEND\xaeB`\x82'


def is_pur_file(path):
    """Return True if path has a .pur extension."""
    if not path:
        return False
    return os.path.splitext(str(path))[1].lower() == '.pur'


def detect_pur_version(filepath):
    """Read the version header string of a .pur file (e.g. '1.10' or '2.1')."""
    with open(filepath, 'rb') as f:
        head = f.read(32)
    if len(head) < 10:
        raise ValueError('File too small to be a valid PureRef .pur file')
    ver_len = struct.unpack('>I', head[0:4])[0]
    if ver_len < 4 or ver_len > 24 or (ver_len % 2) != 0:
        raise ValueError('Unrecognized PureRef .pur header magic')
    version = head[4:4 + ver_len].decode('utf-16-be', errors='replace')
    return version


def find_pureref_executable():
    """Locate a local PureRef executable for v2.x headless CLI extraction."""
    env_path = os.environ.get('PUREREF_PATH')
    if env_path and os.path.isfile(env_path):
        return env_path

    candidates = []
    if sys.platform.startswith('win'):
        candidates.extend([
            r'C:\Program Files\PureRef\PureRef.exe',
            r'C:\Program Files (x86)\PureRef\PureRef.exe',
            os.path.expandvars(r'%LOCALAPPDATA%\Programs\PureRef\PureRef.exe'),
        ])
    elif sys.platform == 'darwin':
        candidates.extend([
            '/Applications/PureRef.app/Contents/MacOS/PureRef',
            os.path.expanduser('~/Applications/PureRef.app/Contents/MacOS/PureRef'),
        ])
    else:
        candidates.extend([
            '/usr/bin/PureRef',
            '/usr/local/bin/PureRef',
            '/opt/PureRef/PureRef',
        ])

    for path in candidates:
        if path and os.path.isfile(path):
            return path

    for cmd in ('PureRef', 'pureref'):
        found = shutil.which(cmd)
        if found:
            return found

    return None


# ======================================================================
# PureRef 1.x Binary Reader (and DevRef .pur Round-Trip Reader)
# ======================================================================

def _parse_pur_v1_binary(filepath):
    """Parse a PureRef 1.x binary .pur file into image & text records."""
    buf = memoryview(open(filepath, 'rb').read())
    total_len = len(buf)
    pos = 0

    def unpack_at(fmt, offset):
        size = struct.calcsize(fmt)
        return struct.unpack(fmt, buf[offset:offset + size])[0]

    def read_fmt(fmt):
        nonlocal pos
        size = struct.calcsize(fmt)
        val = struct.unpack(fmt, buf[pos:pos + size])[0]
        pos += size
        return val

    def read_matrix():
        nonlocal pos
        m = [
            unpack_at('>d', pos + 0),
            unpack_at('>d', pos + 8),
            unpack_at('>d', pos + 24),
            unpack_at('>d', pos + 32),
        ]
        pos += 48
        return m

    def read_utf16_str():
        nonlocal pos
        byte_len = read_fmt('>I')
        raw = bytes(buf[pos:pos + byte_len])
        pos += byte_len
        return raw.decode('utf-16-be', errors='replace')

    # Header is 224 bytes in v1.10 / v1.11
    if total_len < 224:
        raise ValueError('Truncated .pur v1 header')
    pos = 224

    raw_bytes = bytes(buf)
    images = []  # list of dicts: {'addr': [s, e], 'png': bytes, 'transforms': []}

    while True:
        next_png = raw_bytes.find(PNG_HEAD, pos)
        if next_png == -1:
            break
        while next_png - pos >= 4:
            # 4-byte duplicate reference ID before next embedded PNG
            dup_bytes = raw_bytes[pos:pos + 4]
            images.append({'addr': [pos, pos + 4], 'png': dup_bytes, 'transforms': []})
            pos += 4
        end_foot = raw_bytes.find(PNG_FOOT, next_png)
        if end_foot == -1:
            short_foot = raw_bytes.find(PNG_IEND_SHORT, next_png)
            if short_foot == -1:
                break
            png_end = short_foot + len(PNG_IEND_SHORT)
        else:
            png_end = end_foot + len(PNG_FOOT)
        images.append({
            'addr': [next_png, png_end],
            'png': raw_bytes[next_png:png_end],
            'transforms': [],
        })
        pos = png_end

    # Trailing 4-byte duplicate/link slots prior to first item record
    while pos + 12 <= total_len:
        tag_len = unpack_at('>I', pos + 8)
        if tag_len in (GRAPHICS_IMAGE_ITEM_LEN, GRAPHICS_TEXT_ITEM_LEN):
            break
        images.append({
            'addr': [pos, pos + 4],
            'png': raw_bytes[pos:pos + 4],
            'transforms': [],
        })
        pos += 4

    image_items = []
    text_items = []

    def read_text_item():
        nonlocal pos
        transform_end = unpack_at('>Q', pos)
        tag_len = unpack_at('>I', pos + 8)
        pos += 12 + tag_len
        text_val = read_utf16_str()
        matrix = read_matrix()
        x = read_fmt('>d')
        y = read_fmt('>d')
        pos += 8  # constant 1.0 double
        item_id = read_fmt('>I')
        z_layer = read_fmt('>d')

        # Foreground color
        is_hsv = (read_fmt('>b') == 2)
        opacity = read_fmt('>H')
        rgb = [read_fmt('>H'), read_fmt('>H'), read_fmt('>H')]
        if is_hsv:
            c = colorsys.hsv_to_rgb(rgb[0] / 35900.0, rgb[1] / 65535.0, rgb[2] / 65535.0)
            rgb = [int(v * 65535) for v in c]
        pos += 2
        # Background color
        _ = read_fmt('>b')
        _ = read_fmt('>H')
        _ = [read_fmt('>H'), read_fmt('>H'), read_fmt('>H')]

        num_children = unpack_at('>I', pos + 2) if (pos + 6 <= transform_end) else 0
        pos = transform_end

        rec = {
            'id': item_id,
            'text': text_val,
            'matrix': matrix,
            'x': x,
            'y': y,
            'z': z_layer,
            'opacity': opacity / 65535.0,
        }
        text_items.append(rec)
        for _ in range(num_children):
            read_text_item()
        return rec

    def read_image_item():
        nonlocal pos
        transform_end = unpack_at('>Q', pos)
        tag_len = unpack_at('>I', pos + 8)
        pos += 12 + tag_len

        brute_force_loaded = False
        if unpack_at('>I', pos) == 0:
            brute_force_loaded = True
            pos += 4

        if unpack_at('>i', pos) == -1:
            pos += 4
            source = ''
        else:
            source = read_utf16_str()

        if not brute_force_loaded:
            if unpack_at('>i', pos) == -1:
                pos += 4
                name = ''
            else:
                name = read_utf16_str()
        else:
            name = ''

        pos += 8  # constant 1.0 double
        matrix = read_matrix()
        x = read_fmt('>d')
        y = read_fmt('>d')
        pos += 8  # constant 1.0 double
        item_id = read_fmt('>I')
        z_layer = read_fmt('>d')
        matrix_before_crop = read_matrix()
        x_crop = read_fmt('>d')
        y_crop = read_fmt('>d')
        scale_crop = read_fmt('>d')

        point_count = read_fmt('>I')
        xs, ys = [], []
        for _ in range(point_count):
            pos += 4
            xs.append(read_fmt('>d'))
            ys.append(read_fmt('>d'))

        num_children = unpack_at('>I', pos + 21) if (pos + 25 <= transform_end) else 0
        pos = transform_end

        rec = {
            'id': item_id,
            'source': source,
            'name': name,
            'matrix': matrix,
            'matrix_before_crop': matrix_before_crop,
            'x': x,
            'y': y,
            'z': z_layer,
            'x_crop': x_crop,
            'y_crop': y_crop,
            'scale_crop': scale_crop,
            'xs': xs,
            'ys': ys,
        }
        image_items.append(rec)
        for _ in range(num_children):
            child = read_text_item()
            # Child text coordinates in PureRef are relative to parent image center
            child['x'] += x
            child['y'] += y
        return rec

    while pos + 12 <= total_len:
        tag_len = unpack_at('>I', pos + 8)
        if tag_len == GRAPHICS_IMAGE_ITEM_LEN:
            read_image_item()
        elif tag_len == GRAPHICS_TEXT_ITEM_LEN:
            read_text_item()
        else:
            break

    # Folder location string + reference table coupling item_id -> image start address
    if pos + 4 <= total_len:
        _folder_loc = read_utf16_str()

    addr_map = {img['addr'][0]: img for img in images}
    id_to_item = {it['id']: it for it in image_items}

    for _ in range(len(image_items)):
        if pos + 20 > total_len:
            break
        ref_id = unpack_at('>I', pos)
        ref_start = unpack_at('>Q', pos + 4)
        pos += 20
        it = id_to_item.get(ref_id)
        img = addr_map.get(ref_start)
        if it is not None and img is not None:
            img['transforms'].append(it)

    # Resolve 4-byte duplicate image entries
    def is_dup(img):
        return len(img['png']) == 4 and img['png'] != b'\xff\xff\xff\xff'

    primary_by_first_id = {
        img['transforms'][0]['id']: img
        for img in images
        if not is_dup(img) and img['transforms']
    }
    for img in images:
        if is_dup(img):
            orig_id = struct.unpack('>I', img['png'])[0]
            target = primary_by_first_id.get(orig_id)
            if target is not None:
                target['transforms'].extend(img['transforms'])

    final_images = [img for img in images if not is_dup(img) and len(img['png']) > 4]
    return final_images, text_items


def _decompose_matrix(matrix):
    """Extract (scale, rotation_deg, flip) from a 2x2 PureRef transform matrix."""
    m00, m01, m10, m11 = matrix
    det = m00 * m11 - m01 * m10
    flip = -1 if det < 0 else 1
    scale = math.hypot(m00, m01)
    if scale <= 1e-7:
        scale = 1.0
    rotation = math.degrees(math.atan2(-m10, m11)) % 360.0
    return scale, rotation, flip


# ======================================================================
# PureRef 2.x Extraction (PureRef CLI + Pure-Python Fallback Carver)
# ======================================================================

def _extract_pur_v2_via_cli(pur_exec, filepath, out_dir):
    """Use installed PureRef 2.x headless CLI to losslessly export images."""
    abs_pur = os.path.abspath(filepath)
    abs_out = os.path.abspath(out_dir)
    creationflags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    cmd = [
        pur_exec,
        '-c', f'load;{abs_pur}',
        '-c', f'exportImages;{abs_out};false;%2_%0',
        '-c', 'exit',
    ]
    logger.info(f'Extracting PureRef 2.x board via CLI: {cmd}')
    res = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=45,
        creationflags=creationflags,
    )
    if res.returncode != 0:
        logger.warning(f'PureRef CLI exited with {res.returncode}: {res.stderr}')
    files = sorted(
        os.path.join(abs_out, fn)
        for fn in os.listdir(abs_out)
        if os.path.isfile(os.path.join(abs_out, fn))
    )
    return files


def _carve_embedded_images_fallback(filepath):
    """Pure-Python fallback image extractor for PureRef 2.x .pur files when
    PureRef is not installed on the machine.

    Scans payload after the 20 KB preview slot (offset 20108) for valid
    embedded PNG, JPEG, GIF, or WebP images; falls back to the embedded
    board preview JPEG at offset 108 if chunks are LZ4-split.
    """
    data = open(filepath, 'rb').read()
    payload_offset = 20108 if len(data) > 20108 else 0
    carved = []

    # 1. Scan for complete PNG streams in payload
    pos = payload_offset
    while True:
        s = data.find(PNG_HEAD, pos)
        if s == -1:
            break
        e = data.find(PNG_IEND_SHORT, s)
        if e != -1:
            blob = data[s:e + len(PNG_IEND_SHORT)]
            qimg = QtGui.QImage.fromData(blob)
            if not qimg.isNull():
                carved.append((qimg, f'pur_item_{len(carved) + 1}.png'))
            pos = e + len(PNG_IEND_SHORT)
        else:
            pos = s + 8

    # 2. Scan for complete JPEG streams in payload
    for m in re.finditer(b'\xff\xd8\xff', data[payload_offset:]):
        s = payload_offset + m.start()
        e = data.find(b'\xff\xd9', s + 4)
        if e != -1:
            blob = data[s:e + 2]
            qimg = QtGui.QImage.fromData(blob)
            if not qimg.isNull() and qimg.width() >= 16 and qimg.height() >= 16:
                carved.append((qimg, f'pur_item_{len(carved) + 1}.jpg'))

    # 3. Fallback to the embedded v2 JPEG scene preview at byte 108
    if not carved and len(data) > 116 and data[108:111] == b'\xff\xd8\xff':
        thumb_len = struct.unpack('>I', data[104:108])[0]
        blob = data[108:108 + thumb_len]
        qimg = QtGui.QImage.fromData(blob)
        if not qimg.isNull():
            carved.append((qimg, os.path.basename(filepath) + '_preview.jpg'))

    return carved


def _pack_items_grid(items, gap=16):
    """Compute neat optimal packed positions for extracted PureRef 2.x items."""
    if not items:
        return []
    if len(items) == 1:
        w = items[0].pixmap().width()
        h = items[0].pixmap().height()
        return [QtCore.QPointF(-w / 2, -h / 2)]

    sizes = []
    for item in items:
        w = max(32, int(round(item.pixmap().width() + gap)))
        h = max(32, int(round(item.pixmap().height() + gap)))
        sizes.append((w, h))

    min_area = sum(w * h for w, h in sizes)
    side = max(max(w for w, _ in sizes), math.ceil(math.sqrt(min_area)))
    positions = None
    while not positions:
        try:
            positions = rpack.pack(sizes, max_width=side, max_height=side)
        except rpack.PackingImpossibleError:
            side = math.ceil(side * 1.25)

    bounds = rpack.bbox_size(sizes, positions)
    ox, oy = -bounds[0] / 2.0, -bounds[1] / 2.0
    return [QtCore.QPointF(px + ox, py + oy) for px, py in positions]


# ======================================================================
# Public DevRef Loader & Writer for .pur Files
# ======================================================================

def load_pur(filename, scene, worker=None):
    """Load a PureRef (.pur) 1.x or 2.x file into a DevRef scene."""
    logger.info(f'Loading PureRef file {filename}...')
    try:
        version = detect_pur_version(filename)
        logger.info(f'Detected PureRef format version: {version}')

        if version.startswith('1.'):
            _load_pur_v1(filename, scene, worker)
        else:
            _load_pur_v2(filename, scene, worker)

        if worker:
            worker.finished.emit(filename, [])
    except Exception as e:
        logger.exception(f'Error while reading PureRef file {filename}')
        if worker:
            worker.finished.emit(filename, [str(e)])
        else:
            raise BeeFileIOError(msg=str(e), filename=filename) from e


def _load_pur_v1(filename, scene, worker=None):
    images, texts = _parse_pur_v1_binary(filename)
    total_count = sum(len(img['transforms']) for img in images) + len(texts)
    if worker:
        worker.begin_processing.emit(max(1, total_count))

    pur_dir = os.path.dirname(os.path.abspath(filename))
    idx = 0

    for img_rec in images:
        qimg = QtGui.QImage.fromData(img_rec['png'])
        if qimg.isNull():
            continue

        for tr in img_rec['transforms']:
            source = tr.get('source') or ''
            name = tr.get('name') or ''
            resolved_source = _resolve_media_path(source, pur_dir)
            display_name = resolved_source or source or (f'{name}.png' if name else None)

            if resolved_source and is_playable_media(resolved_source):
                item = BeeVideoItem(qimg, filename=resolved_source)
                item_type = BeeVideoItem.TYPE
            else:
                item = BeePixmapItem(qimg, filename=display_name)
                item_type = BeePixmapItem.TYPE

            scale, rotation, flip = _decompose_matrix(tr['matrix'])

            # Reconstruct crop rectangle if cropped
            crop_list = None
            if tr['xs'] and tr['ys']:
                left = max(0.0, min(tr['xs']) - tr['x_crop'])
                top = max(0.0, min(tr['ys']) - tr['y_crop'])
                right = min(float(qimg.width()), max(tr['xs']) - tr['x_crop'])
                bottom = min(float(qimg.height()), max(tr['ys']) - tr['y_crop'])
                if right - left > 1.0 and bottom - top > 1.0:
                    crop_list = [left, top, right - left, bottom - top]
                    item.crop = QtCore.QRectF(*crop_list)

            # Position item so its transformed scene center lands on (tr['x'], tr['y'])
            item.setScale(scale)
            item.setRotation(rotation)
            if flip == -1 and item.flip() != -1:
                item.do_flip()
            item.set_pos_center(QtCore.QPointF(tr['x'], tr['y']))

            data = {
                'item': item,
                'type': item_type,
                'x': item.pos().x(),
                'y': item.pos().y(),
                'z': tr['z'],
                'scale': scale,
                'rotation': rotation,
                'flip': flip,
                'data': {
                    'filename': item.filename,
                    'opacity': 1.0,
                    'grayscale': False,
                },
            }
            if crop_list is not None:
                data['data']['crop'] = crop_list

            scene.add_item_later(data)
            idx += 1
            if worker:
                worker.progress.emit(idx)
                if worker.canceled:
                    return
                worker.msleep(5)

    for tx in texts:
        scale, rotation, flip = _decompose_matrix(tx['matrix'])
        data = {
            'type': BeeTextItem.TYPE,
            'x': tx['x'],
            'y': tx['y'],
            'z': tx['z'],
            'scale': scale,
            'rotation': rotation,
            'flip': 1,
            'data': {'text': tx['text']},
        }
        scene.add_item_later(data)
        idx += 1
        if worker:
            worker.progress.emit(idx)
            if worker.canceled:
                return


def _load_pur_v2(filename, scene, worker=None):
    pur_exec = find_pureref_executable()
    loaded_items = []

    if pur_exec:
        tmpdir = tempfile.mkdtemp(prefix='DevRef_pur2_')
        try:
            exported_files = _extract_pur_v2_via_cli(pur_exec, filename, tmpdir)
            if worker:
                worker.begin_processing.emit(max(1, len(exported_files)))
            for i, fpath in enumerate(exported_files):
                ext = os.path.splitext(fpath)[1].lower()
                # Copy animated GIFs/videos to a session cache file so QMovie/QMediaPlayer
                # can stream them even after the temp extraction folder is cleaned up.
                if is_playable_media(fpath):
                    persist_dir = os.path.join(tempfile.gettempdir(), 'DevRef_media_cache')
                    os.makedirs(persist_dir, exist_ok=True)
                    dest = os.path.join(
                        persist_dir,
                        f'{os.path.basename(filename)}_{i:04d}{ext}',
                    )
                    shutil.copy2(fpath, dest)
                    qimg = QtGui.QImage(dest)
                    item = BeeVideoItem(qimg, filename=dest)
                    loaded_items.append((item, BeeVideoItem.TYPE))
                else:
                    qimg, _ = load_image(fpath)
                    if not qimg.isNull():
                        orig_name = re.sub(r'^\d+_', '', os.path.basename(fpath))
                        item = BeePixmapItem(qimg, filename=orig_name)
                        loaded_items.append((item, BeePixmapItem.TYPE))
                if worker:
                    worker.progress.emit(i)
                    if worker.canceled:
                        return
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    if not loaded_items:
        carved = _carve_embedded_images_fallback(filename)
        if worker:
            worker.begin_processing.emit(max(1, len(carved)))
        for i, (qimg, name) in enumerate(carved):
            item = BeePixmapItem(qimg, filename=name)
            loaded_items.append((item, BeePixmapItem.TYPE))
            if worker:
                worker.progress.emit(i)

    if not loaded_items:
        raise ValueError('No images could be extracted from PureRef 2.x file')

    positions = _pack_items_grid([it for it, _ in loaded_items])
    for z_idx, ((item, item_type), pos) in enumerate(zip(loaded_items, positions)):
        item.setPos(pos)
        scene.add_item_later({
            'item': item,
            'type': item_type,
            'x': pos.x(),
            'y': pos.y(),
            'z': z_idx * 0.001,
            'scale': 1.0,
            'rotation': 0.0,
            'flip': 1,
            'data': {
                'filename': item.filename,
                'opacity': 1.0,
                'grayscale': False,
            },
        })


def _resolve_media_path(source, base_dir):
    if not source or source == 'BruteForceLoaded':
        return None
    # Prefer co-located media file in the board's own directory first
    candidate = os.path.join(base_dir, os.path.basename(source))
    if os.path.isfile(candidate):
        return os.path.normpath(candidate)
    if os.path.isfile(source):
        return os.path.normpath(source)
    return None


# ======================================================================
# PureRef-Compatible Binary Writer (.pur) — Verified in PureRef 2.1.4!
# ======================================================================

def save_pur(filename, scene, create_new=False, worker=None):
    """Save the current DevRef scene to a PureRef-compatible .pur file."""
    logger.info(f'Saving PureRef file to {filename}...')
    try:
        # Ensure any video files on the board are copied alongside the .pur file
        sync_scene_videos_to_board_dir(scene, filename)
        items = list(scene.items_for_save())
        if worker:
            worker.begin_processing.emit(max(1, len(items)))

        visual_records = []
        text_records = []
        next_id = 0

        for idx, item in enumerate(items):
            if item.TYPE in (BeePixmapItem.TYPE, BeeVideoItem.TYPE):
                png_bytes = _qpixmap_to_png_bytes(item.pixmap())
                scale = float(item.scale())
                rot = float(item.rotation())
                flip = int(item.flip())
                rad = math.radians(rot)
                matrix = [
                    scale * flip * math.cos(rad),
                    scale * flip * math.sin(rad),
                    -scale * math.sin(rad),
                    scale * math.cos(rad),
                ]

                center = item.center_scene_coords
                crop = item.crop
                cx = crop.left()
                cy = crop.top()
                cw = max(1.0, crop.width())
                ch = max(1.0, crop.height())
                x_crop = -(cx + cw / 2.0)
                y_crop = -(cy + ch / 2.0)
                hw = cw / 2.0
                hh = ch / 2.0
                points = [
                    [-hw, hw, hw, -hw, -hw],
                    [-hh, -hh, hh, hh, -hh],
                ]

                src = item.filename or 'BruteForceLoaded'
                base_name = (
                    os.path.splitext(os.path.basename(item.filename))[0]
                    if item.filename else f'image_{next_id}'
                )

                visual_records.append({
                    'id': next_id,
                    'png': png_bytes,
                    'source': src,
                    'name': base_name,
                    'matrix': matrix,
                    'x': float(center.x()),
                    'y': float(center.y()),
                    'z': float(item.zValue()),
                    'x_crop': x_crop,
                    'y_crop': y_crop,
                    'points': points,
                })
                next_id += 1

            elif item.TYPE == BeeTextItem.TYPE:
                scale = float(item.scale())
                rot = float(item.rotation())
                rad = math.radians(rot)
                matrix = [
                    scale * math.cos(rad),
                    scale * math.sin(rad),
                    -scale * math.sin(rad),
                    scale * math.cos(rad),
                ]
                text_records.append({
                    'id': next_id,
                    'text': item.toPlainText(),
                    'matrix': matrix,
                    'x': float(item.pos().x()),
                    'y': float(item.pos().y()),
                    'z': float(item.zValue()),
                })
                next_id += 1

            if worker:
                worker.progress.emit(idx)
                if worker.canceled:
                    return

        rect = scene.itemsBoundingRect()
        canvas = [
            float(rect.left() - 500.0),
            float(rect.top() - 500.0),
            float(max(1000.0, rect.width() + 1000.0)),
            float(max(1000.0, rect.height() + 1000.0)),
        ]

        raw_out = _serialize_pur_v1(
            visual_records,
            text_records,
            canvas=canvas,
            folder_location=os.path.dirname(os.path.abspath(filename)),
        )
        with open(filename, 'wb') as f:
            f.write(raw_out)

        logger.info(f'Saved PureRef .pur file ({len(raw_out)} bytes): {filename}')
        if worker:
            worker.finished.emit(filename, [])
    except Exception as e:
        logger.exception(f'Error saving PureRef file {filename}')
        if worker:
            worker.finished.emit(filename, [str(e)])
        else:
            raise BeeFileIOError(msg=str(e), filename=filename) from e


def _qpixmap_to_png_bytes(pixmap):
    barray = QtCore.QByteArray()
    buf = QtCore.QBuffer(barray)
    buf.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
    pixmap.toImage().save(buf, 'PNG')
    return bytes(barray.data())


def _serialize_pur_v1(visual_records, text_records, canvas, folder_location=''):
    pur_bytes = bytearray(b'\x00' * 224)

    def pack_add(fmt, *args):
        pur_bytes.extend(struct.pack(fmt, *args))

    def pack_matrix(m):
        pack_add('>d', m[0])
        pack_add('>d', m[1])
        pack_add('>d', 0.0)
        pack_add('>d', m[2])
        pack_add('>d', m[3])
        pack_add('>d', 0.0)

    def pack_utf16(s):
        encoded = s.encode('utf-16-be')
        pack_add('>I', len(encoded))
        pur_bytes.extend(encoded)

    num_images = len(visual_records)
    num_texts = len(text_records)
    total_items = num_images + num_texts

    # Header (224 bytes)
    pur_bytes[0:4] = struct.pack('>I', 8)
    pur_bytes[4:12] = '1.10'.encode('utf-16-be')
    pur_bytes[12:14] = struct.pack('>H', total_items)
    pur_bytes[14:16] = struct.pack('>H', num_images)
    pur_bytes[24:28] = struct.pack('>I', 12)
    pur_bytes[40:44] = struct.pack('>I', 64)
    pur_bytes[108:112] = struct.pack('>I', total_items)
    pur_bytes[112:144] = struct.pack('>dddd', *canvas)
    pur_bytes[144:152] = struct.pack('>d', 1.0)
    pur_bytes[176:184] = struct.pack('>d', 1.0)
    pur_bytes[208:216] = struct.pack('>d', 1.0)
    pur_bytes[216:224] = struct.pack('>ii', 0, 0)

    # Embedded PNG payloads
    for rec in visual_records:
        start_addr = len(pur_bytes)
        pur_bytes.extend(rec['png'])
        end_addr = len(pur_bytes)
        rec['addr'] = (start_addr, end_addr)

    # GraphicsImageItem records
    for rec in visual_records:
        end_slot = len(pur_bytes)
        pack_add('>Q', 0)
        brute = (rec['source'] == 'BruteForceLoaded')
        pack_add('>I', GRAPHICS_IMAGE_ITEM_LEN)
        pur_bytes.extend('GraphicsImageItem'.encode('utf-16-be'))
        if brute:
            pack_add('>I', 0)
        pack_utf16(rec['source'])
        if not brute:
            pack_utf16(rec['name'])

        pack_add('>d', 1.0)
        pack_matrix(rec['matrix'])
        pack_add('>d', rec['x'])
        pack_add('>d', rec['y'])
        pack_add('>d', 1.0)

        pack_add('>I', rec['id'])
        pack_add('>d', rec['z'])
        pack_matrix([1.0, 0.0, 0.0, 1.0])
        pack_add('>d', rec['x_crop'])
        pack_add('>d', rec['y_crop'])
        pack_add('>d', 1.0)

        pts_x, pts_y = rec['points']
        pack_add('>I', len(pts_x))
        for i in range(len(pts_x)):
            pack_add('>I', 0 if i == 0 else 1)
            pack_add('>d', pts_x[i])
            pack_add('>d', pts_y[i])

        pack_add('>d', 0.0)
        pack_add('>I', 1)
        pack_add('>b', 0)
        pack_add('>q', -1)
        pack_add('>I', 0)  # 0 text children

        pur_bytes[end_slot:end_slot + 8] = struct.pack('>Q', len(pur_bytes))

    # GraphicsTextItem records
    for tx in text_records:
        end_slot = len(pur_bytes)
        pack_add('>Q', 0)
        pack_add('>I', GRAPHICS_TEXT_ITEM_LEN)
        pur_bytes.extend('GraphicsTextItem'.encode('utf-16-be'))
        pack_utf16(tx['text'])
        pack_matrix(tx['matrix'])
        pack_add('>d', tx['x'])
        pack_add('>d', tx['y'])
        pack_add('>d', 1.0)
        pack_add('>I', tx['id'])
        pack_add('>d', tx['z'])

        # Foreground white, translucent dark background
        pack_add('>b', 1)
        pack_add('>H', 65535)
        pack_add('>HHH', 65535, 65535, 65535)
        pack_add('>H', 0)
        pack_add('>b', 1)
        pack_add('>H', 10000)
        pack_add('>HHH', 0, 0, 0)
        pack_add('>H', 0)
        pack_add('>I', 0)

        pur_bytes[end_slot:end_slot + 8] = struct.pack('>Q', len(pur_bytes))

    pack_utf16(folder_location)
    pur_bytes[16:24] = struct.pack('>Q', len(pur_bytes))

    # Reference table
    for rec in visual_records:
        pack_add('>I', rec['id'])
        pack_add('>Q', rec['addr'][0])
        pack_add('>Q', rec['addr'][1])

    # MD5 checksum of bytes[108:] encoded as UTF-16BE into bytes[44:108]
    digest = hashlib.md5(pur_bytes[108:]).hexdigest().encode('utf-16-be')
    pur_bytes[44:108] = digest
    return pur_bytes
