# DevRef — Reference Image & Video Board

**DevRef** is an open-source infinite-canvas reference board for artists, animators, and developers — forked from [BeeRef](https://github.com/rbreu/beeref) and supercharged with **native video playback (`.mp4`, `.mov`, `.webm`, `.mkv`, `.gif`)** and **PureRef (`.pur`) board opening & editing**.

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

## ⌨️ Key Controls & Shortcuts

| Action | Shortcut / Mouse |
| --- | --- |
| **Insert Images or Videos** | Drag & drop files, `Ctrl+V`, or `Ctrl+I` |
| **Open Board (`.devref`, `.bee`, `.pur`)** | `Ctrl+O` or drag & drop board file |
| **Save / Save As (`.devref`, `.bee`, `.pur`)** | `Ctrl+S` / `Ctrl+Shift+S` |
| **Pan / Zoom Canvas** | Middle-Mouse Drag / Scroll Wheel |
| **Play / Pause Selected Video** | `Space` (or click `▶ / ⏸` on video HUD) |
| **Step Video Frame Backward / Forward** | `,` / `.` (or click `<` / `>` on video HUD) |
| **Mute / Unmute Selected Video** | `M` |
| **Cycle Video Speed (`0.25x`..`2.0x`)** | `]` (faster) / `[` (slower) or click speed pill |
| **Crop / Flip H / Flip V / Grayscale** | `Shift+C` / `H` / `V` / `G` |
| **Sample Color from Image or Video Frame** | `S` |
| **Always On Top / Frameless Window** | Right-click → `View → Always On Top` / `Show Title Bar` |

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
