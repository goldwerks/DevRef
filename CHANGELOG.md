# Changelog

All notable changes to **DevRef** (forked from [BeeRef](https://github.com/rbreu/beeref)) are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

---

## [0.6.1] - 2026-12-28

### Added
* **Integrated Dark Title Bar (`DevRefTitleBar`):**
  * Custom dark top bar (`#1a1c20`) visible by default so windows are effortless to grab, move, and manage without clashing bright OS title bars.
  * **Native OS Window Dragging (`startSystemMove`):** Left-click and drag anywhere on the top bar for smooth multi-monitor movement, **Windows 11 Aero Snap**, and **Snap Layouts**; **Double-click** the bar to Maximize / Restore.
  * **Window & Quick-Action Controls:** Built-in **Minimize (`─`)**, **Maximize / Restore (`□`)**, **Close (`✕`)**, **Always-On-Top Pin (`📌`)**, and **Quick Menu (`☰`)** vector buttons.
  * **Dynamic Board Title Sync:** Automatically displays the active `.devref` / `.pur` / `.bee` board name and `*` unsaved indicator.
* **Flicker-Free Minimal Mode (`Ctrl+B`):** Toggling `Show Title Bar` (`Ctrl+B`) hides or reveals the integrated bar instantaneously without recreating the OS window handle (while **Right-Click + Drag** on the canvas continues to move the window even in minimal mode).

### Fixed
* Fixed window initialization order when applying frameless border styles before `BeeGraphicsView` finishes constructing.

---

## [0.6.0] - 2026-12-28

### Added
* **PureRef 1.x / 2.x Keyboard Shortcut Parity:**
  * **Command Palette (`Ctrl+Shift+P`):** Floating searchable launcher displaying all actions and their assigned keyboard shortcuts.
  * **File & Board Shortcuts:** `Ctrl+K` (New Scene), `Ctrl+L` (Open Board), `Ctrl+I` (Insert Images/Videos), `Ctrl+N` (New Note), `Ctrl+S` / `Ctrl+Shift+S` (Save / Save As), `Ctrl+E` (Export Scene), `Ctrl+Alt+I` (Export All Images), `Ctrl+Shift+I` (**Export Selected Images**), `Ctrl+U` (Settings / Preferences), `Ctrl+Shift+U` (Keyboard & Mouse), `Ctrl+Q` (Quit).
  * **Canvas, Align & Pack Shortcuts:** `Ctrl+O` (Optimize / Fit Canvas), `Shift+Z` (Focus Selection), `Ctrl+Shift+G` (**Reset Camera Zoom to 100%**), `Ctrl+P` (Arrange Optimal), `Ctrl+Alt+P` (**Pack All & Optimize**), `Ctrl+Alt+N` (Arrange by Name), **`Ctrl+Left` / `Ctrl+Right` / `Ctrl+Up` / `Ctrl+Down`** (Align Left/Right/Top/Bottom edges), `Ctrl+D` (**Duplicate Selected**), `Esc` (Clear Selection / Cancel Active Mode).
  * **Image Adjustments:** `C` / `Ctrl+Alt+Shift+C` (Crop), `Ctrl+Shift+C` (Reset Cropping), `Ctrl+Shift+T` (Reset Transform), `Alt+G` / `G` (Toggle Grayscale), **`Alt+T` (Toggle Smooth Bilinear vs. Crisp Pixel-Art Sampling)**, `Alt+H` / `Alt+V` (Flip Horizontal/Vertical), `S` (Color Eyedropper).
* **PureRef Window Modes & Theme Presets:**
  * **Transparent to Mouse / Click-Through Overlay (`Ctrl+T`):** Passes mouse clicks straight through DevRef to underlying creative apps (Photoshop, Blender, Krita, ZBrush) for tracing and live reference overlays, with an on-screen exit reminder banner.
  * **Always On Top (`Ctrl+Shift+A`)** and **Always On Bottom (`Ctrl+Shift+B`)** modes.
  * **Lock Window (`Ctrl+W`)** and **Lock Canvas (`Ctrl+R`)** to prevent accidental window or item movement.
  * **Window Minimize (`Ctrl+M`)**, **Maximize / Restore (`Ctrl+F`)**, and **Window Opacity Up/Down (`Ctrl+=` / `Ctrl+-`)**.
  * **Theme Presets:** **`Alt+1` (Dark `#282828`)**, **`Alt+2` (Light)**, and **`Alt+3` (Glass Translucent Overlay)**.
* **PureRef Mouse Controls:**
  * **Right-Click + Drag** anywhere moves the window; a quick **Right-Click** opens the context menu.
  * **`Spacebar` + Left-Click Drag** pans the canvas anywhere (while tapping `Space` without dragging still plays/pauses selected videos).
  * **`Shift + Left-Click`** (alongside `Ctrl + Left-Click`) adds/toggles items in multi-selection.
  * **Native 8-Edge & Corner Resizing** on custom-framed windows via `QWindow.startSystemResize`.
* **Window & Appearance Settings Tab (`Ctrl+U`):** Configure Theme Presets, custom **Canvas Background Color**, **Window Opacity (`15%–100%`)**, **Right-Click Drag Window Move**, **Show Title Bar**, and **Bilinear Sampling**.

### Changed
* Upgraded PyInstaller build configuration (`pyinstaller>=6.22.0`, `upx=False`) and switched click-through mode to native Qt6 `WindowTransparentForInput` to eliminate Windows Defender false-positive heuristics on compiled `DevRef.exe` builds.

---

## [0.5.0] - 2026-12-28

### Added
* **Direct Web Browser Drag-and-Drop (`beeref/fileio/image.py`):**
  * Drag images, animated GIFs, or videos straight from open browser tabs (**ArtStation**, **Pinterest**, **Google Images**, **Pixiv**, **X/Twitter**, **Reddit**, **Discord**, **Behance**, **Imgur**, etc.) directly onto the DevRef canvas.
  * Automatic origin `Referer` + browser `User-Agent` injection for hotlink/Cloudflare-protected CDNs (`cdna/cdnb.artstation.com`, `i.pximg.net`, `i.pinimg.com`, `pbs.twimg.com`, etc.) with native OS `curl` TLS fallback.
  * Unwraps `<a href>`-wrapped `<img srcset>` high-resolution URLs, Google/Bing image redirect links, `og:image` / `og:video` page metadata, `data:image/...;base64,...` URIs, and raw browser `FileContents` / in-memory bitmaps for `blob:` URLs.
  * Pasting (`Ctrl+V`) a direct image or video URL from the clipboard downloads and inserts the media asset automatically.
* **Pause-on-Drop Default & `Videos` Settings Tab:**
  * Newly dropped videos now prime and display **frame 0** immediately at full native resolution and remain **paused** (0% idle CPU/GPU) until played (`Space` or `▶`).
  * Dedicated **Videos** tab in Settings (`Ctrl+U`): configure **Autoplay on drop/open**, **Mute by default**, **Loop playback**, **Copy videos into board folder on save**, **Auto-pause offscreen & minimized videos**, and **Max simultaneous playing videos (`1–32`)**.
  * Added **Play All Videos in Scene** and **Pause All Videos in Scene** under the `Video` menu.
* **Multi-Video Performance Governor (`VideoPlaybackGovernor`):**
  * **Zero-WASAPI Muted Playback:** Muted videos attach no `QAudioOutput` device or audio thread until explicitly unmuted (`M`).
  * **Lazy Decoder Allocation:** Opening saved boards displays poster frames immediately and allocates **zero** hardware video decoders until a user plays, scrubs, or steps a specific video.
  * **Viewport Culling & Decoder Budget:** Automatically suspends decoders for off-screen muted videos and minimized windows, enforces the concurrent active hardware decoder cap (prioritizing selected/hovered and largest visible videos), and applies adaptive FPS throttling on background tiles while keeping the focused video at 60 fps.
  * **Bounded GIF Cache:** Restricts `QMovie.CacheAll` to compact GIFs (`<= 8 MB`) to prevent RAM spikes on large animations.
* **Co-Located Video Folder Saving:**
  * Saving a `.devref`, `.bee`, or `.pur` board automatically copies external or web-dropped video files into the **same folder** as the saved board file (with fast content-hash deduplication and collision-safe naming) so board videos are never lost.

### Fixed
* Fixed boolean INI deserialization in `BeeSettings` (`_cast_bool`) so `false` values persist accurately across restarts.
* Guarded `VideoPlaybackGovernor` against destroyed Qt C++ `QGraphicsItem` wrappers during scene teardown.

---

## [0.4.0] - 2026-12-28

### Added
* **Initial DevRef Fork & Rebrand from BeeRef:**
  * New `DevRef` identity, `.devref` board extension (alongside backward-compatible `.bee`), `devref` / `python -m devref` CLI entry points, and single-file portable Windows `DevRef.exe` PyInstaller build (`DevRef.spec`).
* **Native Video & Animated GIF Canvas Item (`BeeVideoItem`):**
  * Play `.mp4`, `.m4v`, `.mov`, `.webm`, `.mkv`, `.avi`, `.wmv`, animated `.gif`, and animated `.webp` directly on the infinite reference canvas via Qt6 Multimedia (Windows Media Foundation hardware decoding) and `QMovie`.
  * **Interactive On-Canvas Transport HUD:** Hover or select any video for **Play/Pause**, draggable **Timeline Scrubber**, **Frame-by-Frame Stepping (`‹` / `›` or `,` / `.`)**, **Playback Speed Presets (`0.25x`–`2.0x` via `[` / `]`)**, and **Audio Mute/Unmute (`M`)**.
  * Full compatibility with existing canvas tools: **Crop**, **Flip Horizontal/Vertical**, **Rotate**, **Scale**, **Grayscale value-check**, **Opacity**, **Color Eyedropper (`S`)**, **Copy Current Frame to Clipboard (`Ctrl+C`)**, and **Scene Image/SVG Export**.
* **PureRef (`.pur`) Open, Edit & Save Support (`beeref/fileio/pur.py`):**
  * **PureRef 1.x `.pur` Native Binary Reader:** Restores embedded PNGs, exact `(x, y)` scene centers, `z`-order, scale, rotation, horizontal flip, crop polygons, text notes, and linked DevRef videos.
  * **PureRef 2.x `.pur` Reader:** Losslessly extracts original embedded images/GIFs via PureRef 2.x's headless CLI when installed, with a pure-Python binary/media stream fallback carver when PureRef is not installed.
  * **PureRef-Compatible `.pur` Binary Writer:** Save edited boards directly to `*.pur` (`File → Save / Save As...`), verified compatible with PureRef 2.1.x and PureRef 1.11 while round-tripping linked videos in DevRef.

---

## Upstream BeeRef History (Pre-Fork)

### [0.3.3] - 2024-05-05 (BeeRef)
* Added hex color sampler (`Images -> Sample Color`), scroll-wheel panning (`Shift` / `Shift+Ctrl`), and configurable mouse & mouse-wheel controls (`Settings -> Keyboard & Mouse`).
* Fixed EXIF orientation edge cases, threading on image import, and SQLite `VACUUM` disk space reclamation.

### [0.3.2] - 2024-01-21 (BeeRef)
* Added arrange gap setting, per-image opacity, grayscale mode, SVG scene export, and in-app keyboard shortcut editor.

### [0.3.1] - 2023-12-10 (BeeRef)
* Added configurable PNG/JPG storage inside `.bee` SQLite archives, smooth zoom antialiasing, and single-image scene export.

### [0.3.0] - 2023-11-23 (BeeRef)
* Added image cropping, recent files on welcome overlay, `KeyboardSettings.ini`, and persistent window geometry.

### [0.2.0] - 2021-09-06 (BeeRef)
* Added plain text notes, clipboard paste, `.bee` drag-and-drop opening, and single-executable PyInstaller bundling.

### [0.1.0] - 2021-07-10 (BeeRef)
* Initial release of BeeRef by Rebecca Breu.
