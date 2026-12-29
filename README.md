# DevRef — Reference Image & Video Board

**DevRef** is an open-source infinite-canvas reference board for artists, animators, and developers — forked from [BeeRef](https://github.com/rbreu/beeref) and supercharged with **native video playback (`.mp4`, `.mov`, `.webm`, `.mkv`, `.gif`)**, **PureRef (`.pur`) board opening & editing**, **direct web-browser drag-and-drop**, and **PureRef-matched shortcuts & window controls**.

📦 **[Download Portable `DevRef.exe` for Windows (Latest Release)](https://github.com/goldwerks/DevRef/releases/latest)** &nbsp;|&nbsp; 📋 **[View Full Changelog](CHANGELOG.md)**

---

## ✨ What's New in DevRef

### 🎬 Native Video & Animated GIF Support
Drop videos right alongside static reference images on the infinite canvas:
* **Supported Formats:** `.mp4`, `.m4v`, `.mov`, `.webm`, `.mkv`, `.avi`, `.wmv`, plus animated `.gif` and animated `.webp` (hardware-decoded via Windows Media Foundation — no external setup required).
* **Paused on First Frame by Default:** Newly dropped videos decode and display their crisp first frame and remain paused (0% idle CPU/GPU) until you click **Play** (`Space`) — configurable anytime under **Settings → Videos**.
* **On-Canvas Transport HUD:** Hover or select any video to access **Play/Pause**, an interactive **Timeline Scrubber**, **Frame-by-Frame Stepping (`<` / `>`)**, **Playback Speed (`0.25x` – `2.0x`)**, and **Audio Mute/Unmute** (muted by default on drop).
* **Multi-Video Performance Governor:** Built for heavy boards with dozens of videos — muted videos allocate zero WASAPI audio streams, off-screen & minimized videos auto-suspend decoding, simultaneous active decoders are capped (`Settings → Videos`), and background tiles use adaptive FPS throttling while keeping your selected/hovered video at 60 fps.
* **Never Lose Your Videos:** On `Save` (`Ctrl+S`), DevRef automatically copies external/web-dropped video files into the same folder as your saved `.devref` / `.pur` board so references never break.
* **Direct Browser Drag-and-Drop:** Drag images, GIFs, or videos straight from open web pages (ArtStation, Pinterest, Google Images, Pixiv, X/Twitter, Discord, etc.) directly onto the DevRef canvas.

### 📂 PureRef (`.pur`) Open, Edit & Save Support
* **Open `.pur` Boards Directly:** Open or drag-and-drop PureRef `.pur` boards (`Ctrl+O` or file drop).
  * **PureRef 1.x `.pur`:** Native binary parser restores embedded images, exact `(x, y)` coordinates, scale, rotation, horizontal flip, crops, and text notes.
  * **PureRef 2.x `.pur`:** Automatic lossless image extraction via PureRef 2.x's headless CLI (when installed) with a built-in pure-Python LZ4/media fallback extractor when PureRef is not installed.
* **Edit & Save Back to `.pur`:** Save any board directly as `*.pur` (`File → Save` / `Save As...`) in a PureRef-compatible binary format that opens in both **PureRef 2.x** and **DevRef** (even round-tripping linked videos when re-opened in DevRef!).

---

## ⌨️ PureRef-Compatible Controls & Shortcuts

| Action | Shortcut / Mouse |
| --- | --- |
| **Move Window / Context Menu** | **Right-Click + Drag** anywhere / Quick **Right-Click** |
| **Pan / Zoom Canvas** | **Middle-Mouse Drag** or **`Space` + Left Drag** / **Scroll Wheel** |
| **Command Palette** | `Ctrl+Shift+P` |
| **New Scene / Open Board (`.pur`, `.devref`, `.bee`)** | `Ctrl+K` / `Ctrl+L` (or drag & drop board) |
| **Insert Images or Videos / New Note** | `Ctrl+I` (or drag & drop from browser/disk) / `Ctrl+N` |
| **Save / Save As (`.devref`, `.pur`, `.bee`)** | `Ctrl+S` / `Ctrl+Shift+S` |
| **Export Scene / All Images / Selected Images** | `Ctrl+E` / `Ctrl+Alt+I` / `Ctrl+Shift+I` |
| **Duplicate / Select Multiple / Clear Selection** | `Ctrl+D` / `Shift+Click` (or `Ctrl+Click`) / `Esc` |
| **Optimize Canvas / Focus Selection / 100% Zoom** | `Ctrl+O` / `Shift+Z` (or Double-Click) / `Ctrl+Shift+G` |
| **Arrange Optimal / Pack All & Optimize / By Name** | `Ctrl+P` / `Ctrl+Alt+P` / `Ctrl+Alt+N` |
| **Align Left / Right / Top / Bottom** | `Ctrl+Left` / `Ctrl+Right` / `Ctrl+Up` / `Ctrl+Down` |
| **Always On Top / Always On Bottom** | `Ctrl+Shift+A` / `Ctrl+Shift+B` |
| **Transparent to Mouse (Click-Through Overlay)** | `Ctrl+T` *(Focus in Taskbar + `Ctrl+T` to exit)* |
| **Lock Window / Lock Canvas / Toggle Title Bar** | `Ctrl+W` / `Ctrl+R` / `Ctrl+B` *(borderless by default)* |
| **Theme Presets: Dark / Light / Glass** | `Alt+1` / `Alt+2` / `Alt+3` |
| **Window Opacity Up / Down** | `Ctrl+=` / `Ctrl+-` |
| **Crop / Reset Crop / Reset Transform** | `C` / `Ctrl+Shift+C` / `Ctrl+Shift+T` |
| **Flip H / Flip V / Grayscale / Smooth Bilinear** | `Alt+H` (`H`) / `Alt+V` (`V`) / `Alt+G` (`G`) / `Alt+T` |
| **Sample Color (Eyedropper)** | `S` |
| **Settings / Keyboard & Mouse** | `Ctrl+U` / `Ctrl+Shift+U` |
| **Video Play/Pause / Step Frame / Mute / Speed** | `Space` (tap) / `,` & `.` / `M` / `[` & `]` |

---

## 🚀 Installation & Running from Source

Requires **Python 3.10+**:

```bash
git clone https://github.com/goldwerks/DevRef.git
cd DevRef
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
# source .venv/bin/activate

pip install -e .
devref
```

Or run directly as a module:

```bash
python -m devref
```

---

## 📜 License & Attribution

**DevRef** is free and open-source software licensed under the **GNU General Public License v3.0 (GPL-3.0)** — see [LICENSE](LICENSE).

* **DevRef** enhancements (Native Video/MP4 engine, interactive transport HUD, PureRef `.pur` reader/writer): Copyright © 2026 Dmitriy Golovinov.
* Forked from **[BeeRef](https://github.com/rbreu/beeref)**: Copyright © 2021–2024 Rebecca Breu.
* `.pur` 1.x binary specification insights adapted from community format documentation (`FyorDev/PureRef-format`, MIT License).
