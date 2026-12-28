import os
import subprocess
import pytest
from PyQt6 import QtCore, QtGui, QtWidgets

from beeref import constants, fileio
from beeref.items import BeePixmapItem, BeeTextItem, item_registry
from beeref.scene import BeeGraphicsScene
from beeref.video import BeeVideoItem, is_video_file, SPEED_PRESETS


def _make_solid_image(w, h, color):
    img = QtGui.QImage(w, h, QtGui.QImage.Format.Format_ARGB32)
    img.fill(QtGui.QColor(*color))
    return img


def test_devref_branding_and_registry():
    assert constants.APPNAME == 'DevRef'
    assert 'video' in item_registry
    assert item_registry['video'] is BeeVideoItem
    assert is_video_file('reference_walk_cycle.mp4')
    assert is_video_file('CLIP.WEBM')
    assert not is_video_file('still_photo.png')
    assert fileio.is_board_file('board.devref')
    assert fileio.is_board_file('board.bee')
    assert fileio.is_board_file('board.pur')


def test_video_item_controls_and_devref_sqlite_roundtrip(qapp, tmp_path):
    undo = QtGui.QUndoStack()
    scene = BeeGraphicsScene(undo)

    fake_mp4 = tmp_path / 'sample_anim.mp4'
    fake_mp4.write_bytes(b'')  # Empty placeholder file to test metadata & poster persistence

    poster = _make_solid_image(320, 180, (40, 120, 200, 255))
    vid = BeeVideoItem(poster, filename=str(fake_mp4), autoplay=False, muted=True, speed=1.0)
    vid.setPos(120.0, -45.0)
    vid.setScale(1.5)
    vid.setRotation(15.0)
    vid.crop = QtCore.QRectF(10, 10, 200, 120)
    scene.addItem(vid)

    # Test speed cycling & mute toggling
    assert vid.is_muted is True
    vid.toggle_mute()
    assert vid.is_muted is False
    vid.cycle_speed(1)
    assert vid.playback_speed in SPEED_PRESETS and vid.playback_speed != 1.0

    # Save to .devref SQLite archive and reload into a fresh scene
    board_path = str(tmp_path / 'project.devref')
    fileio.save_board(board_path, scene, create_new=True)
    assert os.path.isfile(board_path)

    scene2 = BeeGraphicsScene(QtGui.QUndoStack())
    fileio.load_board(board_path, scene2)
    scene2.add_queued_items()

    loaded = [i for i in scene2.items() if isinstance(i, BeeVideoItem)]
    assert len(loaded) == 1
    lv = loaded[0]
    assert lv.filename == os.path.normpath(str(fake_mp4))
    assert lv.is_muted is False
    assert pytest.approx(lv.scale(), rel=1e-3) == 1.5
    assert pytest.approx(lv.rotation(), rel=1e-3) == 15.0
    assert pytest.approx(lv.crop.width(), rel=1e-3) == 200.0
    scene.clear()
    scene2.clear()


def test_pureref_pur_save_and_load_roundtrip(qapp, tmp_path):
    scene = BeeGraphicsScene(QtGui.QUndoStack())

    img1 = BeePixmapItem(_make_solid_image(200, 100, (220, 80, 60, 255)), filename='hero_pose.png')
    img1.setScale(1.25)
    img1.setRotation(30.0)
    img1.crop = QtCore.QRectF(20, 10, 140, 70)
    img1.set_pos_center(QtCore.QPointF(250.0, -100.0))
    scene.addItem(img1)

    fake_vid_path = tmp_path / 'turnaround.mp4'
    fake_vid_path.write_bytes(b'\x00\x00\x00\x18ftypmp42')
    vid1 = BeeVideoItem(_make_solid_image(320, 180, (50, 190, 130, 255)), filename=str(fake_vid_path), autoplay=False)
    vid1.set_pos_center(QtCore.QPointF(-200.0, 150.0))
    scene.addItem(vid1)

    note = BeeTextItem('Key pose timing notes')
    note.setPos(50.0, 300.0)
    scene.addItem(note)

    pur_path = str(tmp_path / 'board_edit.pur')
    fileio.save_board(pur_path, scene, create_new=True)
    assert os.path.isfile(pur_path)

    # Reload the .pur board in DevRef
    scene2 = BeeGraphicsScene(QtGui.QUndoStack())
    fileio.load_board(pur_path, scene2)
    scene2.add_queued_items()

    pixmaps = [i for i in scene2.items() if type(i) is BeePixmapItem]
    videos = [i for i in scene2.items() if type(i) is BeeVideoItem]
    texts = [i for i in scene2.items() if type(i) is BeeTextItem]

    assert len(pixmaps) == 1
    assert len(videos) == 1
    assert len(texts) == 1
    assert texts[0].toPlainText() == 'Key pose timing notes'
    assert pytest.approx(pixmaps[0].scale(), rel=1e-2) == 1.25
    assert pytest.approx(pixmaps[0].rotation(), rel=1e-2) == 30.0
    assert pytest.approx(pixmaps[0].crop.width(), rel=1e-1) == 140.0
    assert pytest.approx(pixmaps[0].center_scene_coords.x(), abs=1.5) == 250.0
    assert pytest.approx(pixmaps[0].center_scene_coords.y(), abs=1.5) == -100.0
    assert videos[0].filename == os.path.normpath(str(fake_vid_path))

    # If PureRef 2.x is installed on this machine, verify PureRef 2.x opens DevRef's .pur AND DevRef opens PureRef 2.x's .pur!
    pur_exe = r'C:\Program Files\PureRef\PureRef.exe'
    if os.path.isfile(pur_exe):
        export_dir = tmp_path / 'pur2_verify'
        export_dir.mkdir()
        res = subprocess.run(
            [pur_exe, '-c', f'load;{pur_path}', '-c', f'exportImages;{export_dir};false', '-c', 'exit'],
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert res.returncode == 0
        assert len(list(export_dir.iterdir())) == 2

        # Also save a native PureRef 2.x .pur and open it in DevRef!
        native_v2_pur = tmp_path / 'native_v2.pur'
        sample_png = tmp_path / 'sample.png'
        _make_solid_image(128, 128, (90, 140, 240, 255)).save(str(sample_png), 'PNG')
        subprocess.run(
            [pur_exe, '-c', f'load;{sample_png}', '-c', f'save;{native_v2_pur}', '-c', 'exit'],
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert native_v2_pur.is_file()
        scene3 = BeeGraphicsScene(QtGui.QUndoStack())
        fileio.load_board(str(native_v2_pur), scene3)
        scene3.add_queued_items()
        v2_items = [i for i in scene3.items() if isinstance(i, BeePixmapItem)]
        assert len(v2_items) == 1
        assert v2_items[0].pixmap().width() == 128
        scene3.clear()

    scene.clear()
    scene2.clear()
