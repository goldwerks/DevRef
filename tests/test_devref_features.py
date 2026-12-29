import base64
import os
import subprocess
import pytest
from PyQt6 import QtCore, QtGui, QtWidgets

from beeref import constants, fileio
from beeref.config import BeeSettings
from beeref.config.settings import _cast_bool
from beeref.fileio.image import (
    _infer_referer,
    capture_mime_drop_bundle,
    download_or_decode_web_item,
    extract_media_urls_from_html,
    unwrap_redirect_media_url,
)
from beeref.items import BeePixmapItem, BeeTextItem, item_registry
from beeref.scene import BeeGraphicsScene
from beeref.video import (
    BeeVideoItem,
    SPEED_PRESETS,
    VideoPlaybackGovernor,
    is_video_file,
)
from beeref.widgets.settings import SettingsDialog


def _make_solid_image(w, h, color):
    img = QtGui.QImage(w, h, QtGui.QImage.Format.Format_ARGB32)
    img.fill(QtGui.QColor(*color))
    return img


def _image_to_png_bytes(img):
    ba = QtCore.QByteArray()
    buf = QtCore.QBuffer(ba)
    buf.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, 'PNG')
    return bytes(ba.data())


def test_devref_branding_and_default_video_settings(qapp):
    assert constants.APPNAME == 'DevRef'
    assert 'video' in item_registry
    assert item_registry['video'] is BeeVideoItem
    assert is_video_file('reference_walk_cycle.mp4')
    assert is_video_file('CLIP.WEBM')
    assert not is_video_file('still_photo.png')
    assert fileio.is_board_file('board.devref')
    assert fileio.is_board_file('board.bee')
    assert fileio.is_board_file('board.pur')

    # Verify boolean INI casting & default pause-on-drop setting
    assert _cast_bool('false') is False
    assert _cast_bool('true') is True
    settings = BeeSettings()
    settings.remove('Videos/autoplay')
    assert settings.valueOrDefault('Videos/autoplay') is False
    assert settings.valueOrDefault('Videos/mute_by_default') is True
    assert settings.valueOrDefault('Videos/copy_to_board_folder') is True

    # Newly created video item defaults to paused (no autoplay on drag!)
    vid = BeeVideoItem(_make_solid_image(320, 180, (20, 30, 40, 255)), filename='clip.mp4')
    assert vid._user_wants_play is False
    assert vid.is_playing is False

    # Verify SettingsDialog constructs the new Videos tab cleanly
    parent = QtWidgets.QWidget()
    dlg = SettingsDialog(parent)
    tab_widgets = dlg.findChildren(QtWidgets.QTabWidget)
    assert len(tab_widgets) == 1
    tab_titles = [tab_widgets[0].tabText(i) for i in range(tab_widgets[0].count())]
    assert '&Videos' in tab_titles
    dlg.close()


def test_web_page_drag_and_drop_layers(qapp):
    # 1. CDN Referer inference (ArtStation, Pixiv, Pinterest, X)
    assert _infer_referer(
        'https://cdnb.artstation.com/p/assets/images/images/105/medium/art.jpg'
    ) == 'https://www.artstation.com/'
    assert _infer_referer('https://i.pximg.net/img-original/img/123_p0.png') == 'https://www.pixiv.net/'

    # 2. Google Images redirect unwrapping
    wrapped = (
        'https://www.google.com/imgres?imgurl=https%3A%2F%2Fcdna.artstation.com%2Fpose.jpg'
        '&imgrefurl=https%3A%2F%2Fwww.artstation.com%2Fartwork%2F123'
    )
    assert unwrap_redirect_media_url(wrapped) == 'https://cdna.artstation.com/pose.jpg'

    # 3. HTML <a href="page"><img srcset="..."></a> extraction when dragging from web page
    html = (
        '<a href="https://www.artstation.com/artwork/xyz">'
        '<img src="https://cdnb.artstation.com/small/ref.jpg" '
        'srcset="https://cdnb.artstation.com/small/ref.jpg 1x, '
        'https://cdnb.artstation.com/large/ref_hd.jpg 2x">'
        '</a>'
    )
    extracted = extract_media_urls_from_html(html)
    assert extracted == ['https://cdnb.artstation.com/large/ref_hd.jpg']

    mime = QtCore.QMimeData()
    mime.setUrls([QtCore.QUrl('https://www.artstation.com/artwork/xyz')])
    mime.setHtml(html)
    bundle = capture_mime_drop_bundle(mime)
    assert len(bundle) == 1
    assert bundle[0]['url'] == 'https://cdnb.artstation.com/large/ref_hd.jpg'
    assert bundle[0]['referer'] == 'https://www.artstation.com/artwork/xyz'

    # 4. data:image/png;base64,... URI decoding
    png_bytes = _image_to_png_bytes(_make_solid_image(48, 32, (200, 90, 40, 255)))
    data_uri = 'data:image/png;base64,' + base64.b64encode(png_bytes).decode('ascii')
    kind, img, _ = download_or_decode_web_item(data_uri)
    assert kind == 'image'
    assert not img.isNull()
    assert img.width() == 48 and img.height() == 32

    # 5. Browser raw FileContents fallback when URL is blob:...
    blob_mime = QtCore.QMimeData()
    blob_mime.setUrls([QtCore.QUrl('blob:https://discord.com/1234-5678')])
    blob_mime.setData('application/x-qt-windows-mime;value="FileContents"', QtCore.QByteArray(png_bytes))
    blob_bundle = capture_mime_drop_bundle(blob_mime)
    kind2, img2, _ = download_or_decode_web_item(blob_bundle[0])
    assert kind2 == 'image'
    assert not img2.isNull() and img2.width() == 48


def test_videos_copied_into_board_folder_on_save(qapp, tmp_path):
    BeeSettings().setValue('Videos/copy_to_board_folder', True)

    ext_dir = tmp_path / 'downloads'
    ext_dir.mkdir()
    orig_mp4 = ext_dir / 'combat_combo.mp4'
    mp4_payload = b'\x00\x00\x00\x18ftypmp42' + b'A' * 1024
    orig_mp4.write_bytes(mp4_payload)

    scene = BeeGraphicsScene(QtGui.QUndoStack())
    poster = _make_solid_image(320, 180, (40, 120, 200, 255))
    vid = BeeVideoItem(poster, filename=str(orig_mp4), autoplay=False, muted=True, speed=0.5)
    vid.setPos(120.0, -45.0)
    vid.setScale(1.5)
    vid.crop = QtCore.QRectF(10, 10, 200, 120)
    scene.addItem(vid)

    # Save board into a completely separate project folder
    project_dir = tmp_path / 'my_project'
    project_dir.mkdir()
    board_path = str(project_dir / 'anim_study.devref')
    fileio.save_board(board_path, scene, create_new=True)

    # Verify the video was automatically copied next to anim_study.devref!
    copied_mp4 = project_dir / 'combat_combo.mp4'
    assert copied_mp4.is_file()
    assert copied_mp4.read_bytes() == mp4_payload

    # Delete the original video from Downloads to prove the board never loses it!
    orig_mp4.unlink()
    assert not orig_mp4.exists()

    scene2 = BeeGraphicsScene(QtGui.QUndoStack())
    fileio.load_board(board_path, scene2)
    scene2.add_queued_items()

    loaded = [i for i in scene2.items() if isinstance(i, BeeVideoItem)]
    assert len(loaded) == 1
    assert os.path.normcase(loaded[0].filename) == os.path.normcase(str(copied_mp4))
    assert os.path.isfile(loaded[0].filename)
    assert loaded[0].is_playing is False  # Stays paused on open by default
    assert loaded[0]._backend is None     # Zero hardware decoders allocated until user hits Play!

    scene.clear()
    scene2.clear()


def test_multi_video_performance_governor(qapp, tmp_path):
    settings = BeeSettings()
    settings.setValue('Videos/max_simultaneous', 6)
    settings.setValue('Videos/pause_offscreen', True)

    view_win = QtWidgets.QMainWindow()
    view_win.resize(800, 600)
    scene = BeeGraphicsScene(QtGui.QUndoStack())
    gview = QtWidgets.QGraphicsView(scene, view_win)
    gview.get_scale = lambda: 1.0
    view_win.setCentralWidget(gview)
    gview.resize(800, 600)

    videos = []
    for idx in range(16):
        p = _make_solid_image(160, 90, (30, 60, 90, 255))
        v = BeeVideoItem(p, filename=None, autoplay=False, muted=True)
        # Put first 10 inside viewport, last 6 way offscreen at x=50000
        if idx < 10:
            v.setPos((idx % 4) * 100.0, (idx // 4) * 100.0)
        else:
            v.setPos(50000.0 + idx * 500.0, 50000.0)
        scene.addItem(v)
        v._user_wants_play = True
        videos.append(v)

    # Aim viewport at the (0..600, 0..400) cluster of 10 visible videos
    gview.setSceneRect(-1000, -1000, 100000, 100000)
    gview.centerOn(200, 100)

    # Select video #9 so it gets highest priority
    videos[9].setSelected(True)

    gov = VideoPlaybackGovernor.instance()
    assert gov is not None
    for v in videos:
        gov.register(v)
    gov.rebalance()

    # Verify zero QAudioOutput instances were allocated for 16 muted videos
    assert all(v._audio is None for v in videos)

    # Verify offscreen videos (indices 10..15) were suspended
    for off_v in videos[10:]:
        assert off_v._governor_suspended is True

    # Verify concurrent active videos capped at max_simultaneous == 6
    unsuspended = [v for v in videos if not v._governor_suspended]
    assert len(unsuspended) == 6
    assert videos[9] in unsuspended  # Selected video prioritized!

    # Selected video gets 0.0s (full 60fps), background videos throttle when >= 6 active
    assert gov.min_frame_interval_sec(videos[9]) == 0.0
    bg_video = [v for v in unsuspended if v is not videos[9]][0]
    assert gov.min_frame_interval_sec(bg_video) >= 0.030

    scene.clear()
    settings.remove('Videos/max_simultaneous')


def test_real_mp4_primes_frame0_and_stays_paused_by_default(qapp, qtbot):
    mp4 = r'C:\Users\dmitr\OneDrive\Desktop\BLOCKFACE.mp4'
    if not os.path.isfile(mp4):
        pytest.skip('Sample desktop MP4 not present')

    BeeSettings().setValue('Videos/autoplay', False)
    scene = BeeGraphicsScene(QtGui.QUndoStack())
    vid = BeeVideoItem(None, filename=mp4)  # autoplay=None -> reads False from settings
    scene.addItem(vid)

    # Wait until frame 0 primes and automatically pauses
    qtbot.waitUntil(lambda: vid._has_real_frame and not vid._priming_first_frame, timeout=4000)
    qtbot.wait(100)
    assert vid.pixmap().width() == 1540
    assert vid.pixmap().height() == 1144
    assert vid.is_playing is False
    assert vid._audio is None  # Zero WASAPI audio stream while muted!
    scene.clear()


def test_pureref_pur_save_and_load_roundtrip(qapp, tmp_path):
    scene = BeeGraphicsScene(QtGui.QUndoStack())

    img1 = BeePixmapItem(_make_solid_image(200, 100, (220, 80, 60, 255)), filename='hero_pose.png')
    img1.setScale(1.25)
    img1.setRotation(30.0)
    img1.crop = QtCore.QRectF(20, 10, 140, 70)
    img1.set_pos_center(QtCore.QPointF(250.0, -100.0))
    scene.addItem(img1)

    src_dir = tmp_path / 'raw_clips'
    src_dir.mkdir()
    fake_vid_path = src_dir / 'turnaround.mp4'
    fake_vid_path.write_bytes(b'\x00\x00\x00\x18ftypmp42')
    vid1 = BeeVideoItem(_make_solid_image(320, 180, (50, 190, 130, 255)), filename=str(fake_vid_path), autoplay=False)
    vid1.set_pos_center(QtCore.QPointF(-200.0, 150.0))
    scene.addItem(vid1)

    note = BeeTextItem('Key pose timing notes')
    note.setPos(50.0, 300.0)
    scene.addItem(note)

    pur_dir = tmp_path / 'pur_board'
    pur_dir.mkdir()
    pur_path = str(pur_dir / 'board_edit.pur')
    fileio.save_board(pur_path, scene, create_new=True)
    assert os.path.isfile(pur_path)
    # Video copied into pur_board alongside board_edit.pur!
    assert (pur_dir / 'turnaround.mp4').is_file()

    scene2 = BeeGraphicsScene(QtGui.QUndoStack())
    fileio.load_board(pur_path, scene2)
    scene2.add_queued_items()

    pixmaps = [i for i in scene2.items() if type(i) is BeePixmapItem]
    videos = [i for i in scene2.items() if type(i) is BeeVideoItem]
    texts = [i for i in scene2.items() if type(i) is BeeTextItem]

    assert len(pixmaps) == 1
    assert len(videos) == 1
    assert len(texts) == 1
    assert os.path.normcase(videos[0].filename) == os.path.normcase(str(pur_dir / 'turnaround.mp4'))

    scene.clear()
    scene2.clear()


def test_pureref_shortcuts_modes_and_alignment(qapp):
    from beeref.actions.actions import actions
    from beeref.view import BeeGraphicsView
    from beeref.widgets.command_palette import CommandPaletteDialog

    # 1. Ensure zero duplicate default shortcuts across the entire PureRef keymap
    seen_shortcuts = {}
    for act in actions.values():
        if act.id.startswith('recent_files_'):
            continue
        for sc in act.shortcuts:
            norm = QtGui.QKeySequence(sc).toString()
            assert norm not in seen_shortcuts, (
                f'Duplicate shortcut {sc} ({norm}) on {act.id} and {seen_shortcuts[norm]}'
            )
            seen_shortcuts[norm] = act.id

    # 2. Verify core PureRef bindings match PureRef 1:1
    assert 'Ctrl+L' in actions['open'].shortcuts
    assert 'Ctrl+K' in actions['new_scene'].shortcuts
    assert 'Ctrl+N' in actions['insert_text'].shortcuts
    assert 'Ctrl+U' in actions['settings'].shortcuts
    assert 'Ctrl+Shift+P' in actions['command_palette'].shortcuts
    assert 'Ctrl+O' in actions['fit_scene'].shortcuts
    assert 'Ctrl+P' in actions['arrange_optimal'].shortcuts
    assert 'Ctrl+Alt+P' in actions['pack_all_and_optimize'].shortcuts
    assert 'Ctrl+D' in actions['duplicate'].shortcuts
    assert 'Ctrl+T' in actions['transparent_to_mouse'].shortcuts
    assert 'Ctrl+Shift+A' in actions['always_on_top'].shortcuts
    assert 'Ctrl+W' in actions['lock_window'].shortcuts
    assert 'Ctrl+R' in actions['lock_canvas'].shortcuts
    assert 'Alt+G' in actions['grayscale'].shortcuts
    assert 'Alt+T' in actions['bilinear_sampling'].shortcuts
    assert 'Alt+1' in actions['preset_dark'].shortcuts
    assert 'Alt+3' in actions['preset_glass'].shortcuts

    # 3. Test PureRef Align, Duplicate, Lock Canvas, Presets & Command Palette on BeeGraphicsView
    win = QtWidgets.QMainWindow()
    view = BeeGraphicsView(qapp, win)

    a = BeePixmapItem(_make_solid_image(100, 80, (200, 50, 50, 255)), filename='a.png')
    b = BeePixmapItem(_make_solid_image(120, 60, (50, 200, 50, 255)), filename='b.png')
    a.setPos(50.0, 100.0)
    b.setPos(250.0, 220.0)
    view.scene.addItem(a)
    view.scene.addItem(b)
    a.setSelected(True)
    b.setSelected(True)

    # Align Left (Ctrl+Left)
    view.on_action_align_left()
    assert pytest.approx(a.pos().x(), abs=0.5) == 50.0
    assert pytest.approx(b.pos().x(), abs=0.5) == 50.0

    # Align Top (Ctrl+Up)
    view.on_action_align_top()
    assert pytest.approx(a.pos().y(), abs=0.5) == 100.0
    assert pytest.approx(b.pos().y(), abs=0.5) == 100.0

    # Duplicate (Ctrl+D)
    view.on_action_duplicate()
    user_items = [i for i in view.scene.items() if hasattr(i, 'save_id')]
    assert len(user_items) == 4

    # Lock Canvas (Ctrl+R) blocks deletion
    view.on_action_lock_canvas(True)
    assert view.scene.canvas_locked is True
    view.on_action_delete_items()
    assert len([i for i in view.scene.items() if hasattr(i, 'save_id')]) == 4
    view.on_action_lock_canvas(False)

    # Theme presets (Alt+3 Glass, Alt+1 Dark)
    view.on_action_preset_glass()
    assert view.settings.valueOrDefault('View/theme_preset') == 'glass'
    assert view.settings.valueOrDefault('View/window_opacity') == 78
    view.on_action_preset_dark()
    assert view.settings.valueOrDefault('View/theme_preset') == 'dark'
    assert view.settings.valueOrDefault('View/window_opacity') == 100

    # Command Palette (Ctrl+Shift+P)
    palette = CommandPaletteDialog(view)
    palette._filter_items('pack')
    assert palette.list_widget.count() >= 1
    palette.close()

    view.scene.clear()


def test_custom_dark_titlebar_and_window_controls(qapp):
    from beeref.__main__ import BeeRefMainWindow
    from beeref.widgets.titlebar import DevRefTitleBar

    BeeSettings().remove('View/show_titlebar')
    win = BeeRefMainWindow(qapp)
    assert hasattr(win, 'title_bar')
    assert isinstance(win.title_bar, DevRefTitleBar)
    assert win.title_bar.isHidden() is False
    assert win.title_bar.title_label.text() == 'DevRef'

    # Updating window title updates the custom title bar text automatically
    win.setWindowTitle('character_sheet.devref* - DevRef')
    assert win.title_bar.title_label.text() == 'character_sheet.devref* - DevRef'

    # Ctrl+B toggles title bar visibility cleanly without destroying window
    win.view.on_action_show_titlebar(False)
    assert win.title_bar.isHidden() is True
    win.view.on_action_show_titlebar(True)
    assert win.title_bar.isHidden() is False
    win.close()
