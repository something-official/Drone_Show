# Drone Show

Turn any portrait or photo into a 3D night-sky drone light show animation with twinkling stars, a city skyline silhouette, fireworks, camera sway, and optional drone-formed text.

## Animation Sequence

1. **Launch (`0.0s – 3.2s`)**: Drones rise from behind the city skyline into the sky.
2. **Vortex (`3.2s – 6.6s`)**: Drones swirl in a colorful 3D vortex.
3. **Sphere (`6.6s – 13.6s`)**: Swarm morphs into a rotating glowing sphere as fireworks begin.
4. **Portrait (`13.6s – 18.2s+`)**: Sphere coherently morphs into your photo with subtle 3D depth relief, a sweeping shimmer effect, and optional drone text underneath.

---

## Requirements & Setup

### Core Dependencies
- Python 3.9+
- `numpy`, `Pillow`, `pygame` (listed in `requirements.txt`)
- `ffmpeg` (required for `--export` MP4 rendering; or install `imageio-ffmpeg`)

### Desktop (Linux / macOS / Windows)
```bash
pip install -r requirements.txt
```

### Android (Termux)
`pygame` requires SDL2 development libraries to build on Termux:
```bash
pkg install -y python ffmpeg sdl2 sdl2-image sdl2-mixer sdl2-ttf
pip install -r requirements.txt
```

---

## Quick Start

### Option 1: Auto-detect photo in project folder
Place any supported image (`.jpg`, `.jpeg`, `.jfif`, `.png`, `.webp`, `.bmp`, `.tif`, `.tiff`, `.gif`) in the same folder as `main.py`. The script automatically picks the **newest** image in the folder (skipping files starting with `drone_show` or `screenshot`).

```bash
# Live interactive window (Desktop / Termux-X11)
python3 main.py

# Render to MP4 video (headless, works everywhere including Termux)
python3 main.py --export output.mp4

# Export as a standalone interactive HTML web page
python3 main.py --export preview.html

# Launch the local Web Studio UI (http://localhost:8000)
python3 main.py --serve
```

### Option 2: Specify an image path directly
```bash
python3 main.py --photo /path/to/photo.jpg --export output.mp4
```

### Android Gallery Preview (Termux)
After exporting an MP4 on Termux, copy it to your Camera Roll and trigger the media scanner:
```bash
cp output.mp4 /storage/emulated/0/DCIM/Camera/
am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///storage/emulated/0/DCIM/Camera/output.mp4
```

---

## CLI Reference

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--photo PATH [PATH ...]` | Auto (newest in folder) | Path(s) to one or more input images (multiple photos morph sequentially). |
| `--hold SEC` | `6.5` | Seconds to hold each portrait when using multiple photos. |
| `--intro MODE` | `none` | Optional 3D intro formation before portrait: `none`, `countdown` (`3-2-1`), `heart`, or `helix`. |
| `--formation MODE` | `sphere` | Pre-portrait 3D formation: `sphere`, `torus`, `galaxy`, or `starburst`. |
| `--morph MODE` | `top-down` | Portrait reveal pattern: `top-down`, `center-out`, `radial`, `spiral`, or `wave`. |
| `--curl FLOAT` | `0.35` | Orbital curl strength during transitions (`0` = straight). |
| `--theme NAME` | `classic` | Color theme for sky, swarm, and fireworks: `classic`, `aurora`, `cyberpunk`, `sunset`, or `ice`. |
| `--shimmer MODE` | `down` | Portrait shimmer animation: `down`, `radial`, or `wave`. |
| `--stage MODE` | `city` | Horizon environment: `city`, `lake` (water reflection), `mountains`, or `none`. |
| `--finale "MSG"` | `None` | Optional full-screen 3D drone message at the end of the show. |
| `--serve` | `False` | Start the local Web Studio UI (`http://localhost:8000`) to upload photos and configure shows. |
| `--port INT` | `8000` | Port used by `--serve`. |
| `--preset MODE` | `normal` | Render preset: `fast` uses `720x1280` & `4500` drones for quick exports. |
| `--drones N` | `7000` (`4500` fast) | Target number of drones/dots used for the portrait. |
| `--export OUT.mp4\|OUT.html` | `None` | Render to an H.264 MP4 video or a standalone interactive HTML5 Canvas web page. |
| `--duration SEC` | `28.0` | Total video duration in seconds when using `--export`. |
| `--fps FPS` | `30` | Frames per second when using `--export`. |
| `--size WxH` | `1080x1920` (export) / auto (live) | Output resolution, e.g., `1080x1920` (vertical) or `1280x720` (landscape). |
| `--text "CAPTION"` | `None` | Optional caption formed by drones below the portrait. |
| `--color MODE` | `warm` | Drone color palette on the portrait: `warm`, `photo`, or `white`. |
| `--bg MODE` | `auto` | Background removal: `auto` (border flood-fill), `ai` (uses `rembg`), or `keep` (whole photo). |
| `--dark-cut PCT` | `16` | Percentage (`0–60`) of darkest pixels left empty. Higher values increase contrast. |
| `--invert` | `False` | Invert brightness mapping (helpful for dark subjects on bright backgrounds). |
| `--music PATH` | Auto (first audio in folder) | Audio file (`.mp3`, `.wav`, `.ogg`, `.m4a`, `.flac`) to play or mux into export. |
| `--no-music` | `False` | Disable audio playback and export muxing. |
| `--loop` | `False` | Automatically restart the animation in live mode. |
| `--loop-after SEC` | `40.0` | Seconds before restarting when `--loop` is enabled. |
| `--seed INT` | `7` | Random seed for starfield, drone delays, and fireworks. |
| `--help` | — | Show CLI help message. |

---

## Web HTML Export Controls

When exporting to `.html` (`--export preview.html`), you get a self-contained single-file web page with both **on-screen touch/mouse controls** and **keyboard shortcuts**:

- `G` — Open / Close **Show Studio Settings** drawer (customize Theme, Formation, Morph, Curl, Shimmer, Stage, Intro, Colors, Contrast, Invert, Finale Message, Upload Photo, Upload Music, and Export Video / Export HTML)
- `SPACE` (or tap/click canvas) — Play / Pause
- `Drag / Swipe` — 3D Orbit camera around the sphere & portrait
- `Scroll / Pinch` — Zoom in / out
- `C` — Reset camera angle & zoom
- `R` — Restart animation
- `←` / `→` — Seek backward / forward 2 seconds
- `L` — Toggle Loop
- `S` — Save PNG screenshot
- `F` — Toggle Fullscreen
- `M` — Mute / Unmute music or toggle procedural Web Audio SFX
- `H` — Hide / Show HUD controls
- **Load Photo** button (or drag-and-drop an image onto the canvas) — Swap the portrait directly in the browser
- **Settings (`G`)** — Full client-side studio (upload photo/music, adjust all formations/morphs/themes, auto-saves to `localStorage`, **Reset Defaults**, and export `.mp4`/`.webm` video or standalone `.html`)

### Static Hosting (GitHub Pages / Vercel)
`index.html` is 100% self-contained with zero backend required. Push the repository to GitHub Pages or Vercel—visitors will see the default show immediately and can customize everything, upload their own photo & music, and export their own video or HTML right in the browser.

---

## Live Window Controls

When running without `--export`:
- `SPACE` — Pause / Resume
- `R` — Restart animation
- `F` — Toggle fullscreen
- `S` — Save screenshot (`screenshot_00.png`, etc.)
- `ESC` — Quit

---

## Example Commands

```bash
# Vertical short with original photo colors and drone caption
python3 main.py --photo portrait.jpg --color photo --text "WELCOME" --export short.mp4

# Landscape 720p render keeping the full background
python3 main.py --photo landscape.jpg --size 1280x720 --bg keep --export wide.mp4

# High-contrast portrait with 10,000 drones and custom audio
python3 main.py --photo portrait.jpg --drones 10000 --dark-cut 22 --music soundtrack.mp3 --export hd_show.mp4
```

---

## Project Structure

```text
Self Animation/
├── main.py                 # Main animation, CLI, & MP4 export engine
├── web_export.py           # Standalone interactive HTML5 exporter
├── studio.py               # Local Web Studio HTTP server (--serve)
├── requirements.txt        # Python dependencies
├── README.md               # Project documentation
└── IMG-20261003-WA0029.jpg # Your input photo
```
