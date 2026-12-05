#!/usr/bin/env python3
"""
Drone Show — turn a photo into a 3D night-sky drone light show.

Sequence: launch -> vortex -> glowing sphere -> portrait (with fireworks & skyline).
"""
import argparse
import glob
import math
import os
import shutil
import subprocess
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
IMG_EXT = (".jpg", ".jpeg", ".jfif", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif")
AUDIO_EXT = (".mp3", ".wav", ".ogg", ".m4a", ".flac")

# Timeline (seconds)
T_LAUNCH = 3.2
T_VORTEX_END = 6.6
T_SPHERE_START = 6.6
T_SPHERE_FORMED = 9.6
T_SPHERE_END = 13.6
T_FACE_START = 13.6
T_FACE_FORMED = 18.2
FIREWORK_START = 7.0

WINDOW_ASPECT = 16 / 9
CAM_D = 2.3
WARM = np.array([1.0, 0.80, 0.70], np.float32)

THEMES = {
    "classic": {
        "sky": ([3, 4, 12], [8, 7, 24], [34, 14, 58]),
        "warm": [1.0, 0.80, 0.70],
        "swarm_hue": (0.0, 1.0),
        "fw": [[255, 90, 160], [255, 210, 80], [90, 255, 160], [80, 200, 255], [190, 110, 255], [255, 140, 60], [255, 255, 255]],
    },
    "aurora": {
        "sky": ([2, 8, 12], [5, 22, 28], [10, 48, 44]),
        "warm": [0.55, 1.0, 0.82],
        "swarm_hue": (0.35, 0.78),
        "fw": [[80, 255, 180], [90, 220, 255], [170, 120, 255], [190, 255, 140], [255, 255, 255]],
    },
    "cyberpunk": {
        "sky": ([5, 3, 16], [16, 6, 36], [48, 8, 52]),
        "warm": [0.45, 0.92, 1.0],
        "swarm_hue": (0.48, 0.92),
        "fw": [[0, 245, 255], [255, 50, 180], [180, 80, 255], [255, 220, 60], [255, 255, 255]],
    },
    "sunset": {
        "sky": ([10, 5, 18], [32, 12, 34], [82, 28, 32]),
        "warm": [1.0, 0.76, 0.52],
        "swarm_hue": (0.92, 1.12),
        "fw": [[255, 160, 60], [255, 90, 120], [255, 220, 110], [220, 120, 255], [255, 255, 255]],
    },
    "ice": {
        "sky": ([4, 8, 16], [10, 18, 36], [24, 42, 72]),
        "warm": [0.82, 0.92, 1.0],
        "swarm_hue": (0.52, 0.65),
        "fw": [[140, 210, 255], [200, 235, 255], [110, 160, 255], [255, 255, 255]],
    },
}

BAYER = np.array(
    [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]],
    np.float32,
) / 16.0

PALETTE = np.array(
    [
        [255, 90, 160],
        [255, 210, 80],
        [90, 255, 160],
        [80, 200, 255],
        [190, 110, 255],
        [255, 140, 60],
        [255, 255, 255],
    ],
    np.float32,
) / 255

OFFS_CACHE = {}


# Helpers
def sstep(x):
    """Quintic smoothstep over [0, 1]."""
    x = np.clip(x, 0.0, 1.0)
    return x * x * x * (x * (x * 6 - 15) + 10)


def find_photo(explicit=None):
    """Return list of explicit photo paths or [newest image] in the script directory."""
    if explicit:
        paths = [explicit] if isinstance(explicit, str) else list(explicit)
        for p in paths:
            if not os.path.isfile(p):
                sys.exit(f"Photo not found: {p}")
        return paths
    cands = []
    for f in os.listdir(HERE):
        p = os.path.join(HERE, f)
        if os.path.isfile(p) and f.lower().endswith(IMG_EXT) and not f.lower().startswith(("drone_show", "screenshot")):
            cands.append(p)
    if cands:
        return [max(cands, key=os.path.getmtime)]
    demo = sorted(glob.glob(os.path.join(HERE, "samples", "*")))
    demo = [d for d in demo if d.lower().endswith(IMG_EXT)]
    if demo:
        return [demo[0]]
    sys.exit("No photo found. Place an image (.jpg/.png/...) in this folder or pass --photo.")


def find_audio(explicit=None):
    """Return explicit audio path or first audio file in the script directory."""
    if explicit:
        return explicit if os.path.isfile(explicit) else None
    for f in sorted(os.listdir(HERE)):
        if f.lower().endswith(AUDIO_EXT):
            return os.path.join(HERE, f)
    return None


def find_ffmpeg():
    """Locate ffmpeg executable on PATH or via imageio-ffmpeg."""
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


# Portrait Generation
def background_mask(im):
    """Estimate foreground mask by flood-filling from image borders."""
    small = im.copy()
    small.thumbnail((320, 320))
    small = small.filter(ImageFilter.GaussianBlur(1.5))
    w, h = small.size
    arr0 = np.asarray(small, dtype=np.float32)
    border_px = np.concatenate([arr0[0, :], arr0[-1, :], arr0[:, 0], arr0[:, -1]], axis=0)
    thresh = 24 if float(np.std(border_px)) < 18.0 else 44
    marker = (1, 254, 3)
    seeds = []
    for k in range(0, 9):
        f = k / 8
        seeds += [(int(f * (w - 1)), 0), (int(f * (w - 1)), h - 1), (0, int(f * (h - 1))), (w - 1, int(f * (h - 1)))]
    for sd in seeds:
        if small.getpixel(sd) != marker:
            ImageDraw.floodfill(small, sd, marker, thresh=thresh)
    arr = np.asarray(small)
    bg = np.all(arr == np.array(marker), axis=-1)
    m = Image.fromarray((~bg * 255).astype(np.uint8))
    m = m.filter(ImageFilter.MedianFilter(5))
    m = m.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(7))
    m = m.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    return m


def hex_lattice(w, h, s):
    """Generate hexagonal lattice coordinates within (w, h) at spacing s."""
    dy = s * 0.8660254
    nj, ni = int(h / dy) + 1, int(w / s) + 2
    jj, ii = np.meshgrid(np.arange(nj), np.arange(ni), indexing="ij")
    X = ii * s + (jj % 2) * s * 0.5
    Y = jj * dy
    ok = (X < w - 1) & (Y < h - 1)
    return X[ok], Y[ok], ii[ok], jj[ok]


def build_portrait(path, target_n, args):
    """Convert input image into 3D drone coordinates, colors, and brightness."""
    raw_im = ImageOps.exif_transpose(Image.open(path))
    raw_im.thumbnail((900, 900), Image.LANCZOS)
    alpha_mask = None
    if raw_im.mode in ("RGBA", "LA") or (raw_im.mode == "P" and "transparency" in raw_im.info):
        rgba = raw_im.convert("RGBA")
        a = rgba.split()[-1]
        frac_a = (np.asarray(a) > 127).mean()
        if 0.05 < frac_a < 0.96:
            alpha_mask = a
        im = rgba.convert("RGB")
    else:
        im = raw_im.convert("RGB")

    mask_img = alpha_mask
    if mask_img is None and args.bg != "keep":
        try:
            if args.bg == "ai":
                from rembg import remove
                cut = remove(im)
                mask_img = cut.split()[-1]
            else:
                mask_img = background_mask(im).resize(im.size, Image.BILINEAR)
        except Exception as e:
            print(f"[!] background removal skipped ({e})")
        if mask_img is not None:
            frac = (np.asarray(mask_img) > 127).mean()
            if frac < 0.08 or frac > 0.97:
                mask_img = None
    if mask_img is not None:
        bbox = mask_img.point(lambda v: 255 if v > 127 else 0).getbbox()
        pad = int(0.03 * max(im.size))
        bbox = (
            max(0, bbox[0] - pad),
            max(0, bbox[1] - pad),
            min(im.size[0], bbox[2] + pad),
            min(im.size[1], bbox[3] + pad),
        )
        im, mask_img = im.crop(bbox), mask_img.crop(bbox)

    w, h = im.size
    rgb = np.asarray(im).astype(np.float32) / 255.0
    lum = rgb @ np.array([0.299, 0.587, 0.114], np.float32)

    if mask_img is not None:
        mask = np.asarray(mask_img) > 127
    else:
        yy, xx = np.mgrid[0:h, 0:w]
        mask = (((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2) <= 1.0

    lo, hi = np.percentile(lum[mask], (2, 98))
    tone = np.clip((lum - lo) / max(hi - lo, 1e-3), 0, 1)
    if args.invert:
        tone = 1 - tone
    t8 = Image.fromarray((tone * 255).astype(np.uint8))
    blur = np.asarray(t8.filter(ImageFilter.GaussianBlur(max(w, h) / 45))).astype(np.float32) / 255
    tone = np.clip(tone + 1.1 * (tone - blur), 0, 1)
    thr = np.percentile(tone[mask], args.dark_cut)

    def keep_for(s):
        X, Y, ii, jj = hex_lattice(w, h, s)
        xi, yi = X.astype(int), Y.astype(int)
        tv = tone[yi, xi]
        ok = mask[yi, xi] & (tv + (BAYER[jj % 4, ii % 4] - 0.5) * 0.35 > thr)
        return X[ok], Y[ok], tv[ok], rgb[yi[ok], xi[ok]]

    lo_s, hi_s = 1.0, float(max(w, h))
    for _ in range(28):
        mid = (lo_s + hi_s) / 2
        if len(keep_for(mid)[0]) > target_n:
            lo_s = mid
        else:
            hi_s = mid
    s_img = hi_s
    X, Y, tv, col = keep_for(s_img)

    PH = 1.18
    sc = min(PH / h, 0.90 / w)
    x = (X - w / 2) * sc
    y = -(Y - h / 2) * sc
    x -= (x.max() + x.min()) / 2
    y -= (y.max() + y.min()) / 2
    y += 0.03

    rx = x / max(np.abs(x).max(), 1e-3)
    ry = y / max(np.abs(y).max(), 1e-3)
    z = -(0.11 * np.sqrt(np.clip(1 - 0.55 * rx ** 2 - 0.35 * ry ** 2, 0, 1)) + 0.035 * tv)
    pts = np.stack([x, y, z], 1).astype(np.float32)

    theme_warm = np.array(THEMES[getattr(args, "theme", "classic")]["warm"], np.float32)
    if args.color == "photo":
        c = col / np.maximum(col.max(1, keepdims=True), 0.35)
        c = 0.65 * c + 0.35 * theme_warm
    elif args.color == "white":
        c = np.ones_like(col) * np.array([1.0, 0.97, 0.92], np.float32)
    else:
        c = np.ones_like(col) * theme_warm
    bri = 0.45 + 0.55 * np.clip(tv, 0, 1)
    return pts, c.astype(np.float32), bri.astype(np.float32), s_img * sc


def text_points(text, spacing, y_center, max_w=0.86, height=0.085):
    """Sample 3D drone points for an optional caption below the portrait."""
    fonts = [
        "DejaVuSans-Bold.ttf",
        "arialbd.ttf",
        "Arial Bold.ttf",
        "Helvetica.ttc",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    font = None
    for f in fonts:
        try:
            font = ImageFont.truetype(f, 200)
            break
        except Exception:
            pass
    if font is None:
        font = ImageFont.load_default()
    img = Image.new("L", (3000, 360), 0)
    ImageDraw.Draw(img).text((20, 20), text, fill=255, font=font)
    bb = img.getbbox()
    if not bb:
        return np.zeros((0, 3), np.float32)
    img = img.crop(bb)
    w, h = img.size
    sc = min(height / h, max_w / w)
    X, Y, _, _ = hex_lattice(w, h, spacing / sc)
    a = np.asarray(img)
    ok = a[Y.astype(int), X.astype(int)] > 127
    X, Y = X[ok], Y[ok]
    x = (X - w / 2) * sc
    y = -(Y - h / 2) * sc + y_center
    return np.stack([x, y, np.full_like(x, -0.02)], 1).astype(np.float32)


def fit_to_n(pts, N, rng, col=None, bri=None):
    """Resample/pad a point cloud (and optional col/bri) to exact count N and band-order it."""
    if len(pts) == 0:
        z_pts = np.zeros((N, 3), np.float32)
        if col is not None and bri is not None:
            return z_pts, np.ones((N, 3), np.float32), np.ones(N, np.float32)
        return z_pts
    if len(pts) < N:
        idx = rng.integers(0, len(pts), N)
        out = pts[idx] + rng.normal(0, 0.0025, (N, 3)).astype(np.float32)
        out_c = col[idx] if col is not None else None
        out_b = bri[idx] if bri is not None else None
    elif len(pts) > N:
        idx = np.linspace(0, len(pts) - 1, N, dtype=int)
        out = pts[idx]
        out_c = col[idx] if col is not None else None
        out_b = bri[idx] if bri is not None else None
    else:
        out = pts.copy()
        out_c = col.copy() if col is not None else None
        out_b = bri.copy() if bri is not None else None
    nb = max(20, int(math.sqrt(N) * 0.8))
    band = np.floor((out[:, 1].max() - out[:, 1]) / (np.ptp(out[:, 1]) + 1e-6) * (nb - 1e-3)).astype(int)
    order = np.lexsort((out[:, 0], band))
    out = out[order].astype(np.float32)
    if out_c is not None and out_b is not None:
        return out, out_c[order].astype(np.float32), out_b[order].astype(np.float32)
    return out


def heart_points(N, rng):
    """Generate a 3D heart point cloud of size N."""
    u = rng.uniform(0, 2 * math.pi, N)
    r = rng.uniform(0.78, 1.0, N) ** 0.5
    x = 16.0 * (np.sin(u) ** 3) * r
    y = (13.0 * np.cos(u) - 5.0 * np.cos(2 * u) - 2.0 * np.cos(3 * u) - np.cos(4 * u)) * r
    z = rng.normal(0, 1.4, N) * (1.0 - 0.3 * r)
    pts = np.stack([x, y, z], 1) * np.float32(0.024)
    pts[:, 1] += 0.05
    pts = fit_to_n(pts, N, rng)
    t_col = np.clip((pts[:, 1] - pts[:, 1].min()) / (np.ptp(pts[:, 1]) + 1e-6), 0, 1)[:, None]
    col = (1 - t_col) * np.array([1.0, 0.20, 0.45], np.float32) + t_col * np.array([1.0, 0.72, 0.82], np.float32)
    bri = np.full(N, 0.92, np.float32)
    return pts, col.astype(np.float32), bri


def helix_points(N):
    """Generate a 3D double-helix point cloud of size N."""
    n_strand = int(N * 0.38)
    n_rungs = N - 2 * n_strand
    t1 = np.linspace(-2.5 * math.pi, 2.5 * math.pi, n_strand)
    y1 = np.linspace(-0.52, 0.52, n_strand)
    s1 = np.stack([0.24 * np.cos(t1), y1, 0.24 * np.sin(t1)], 1)
    s2 = np.stack([0.24 * np.cos(t1 + math.pi), y1, 0.24 * np.sin(t1 + math.pi)], 1)
    c1 = np.tile(np.array([0.25, 0.88, 1.0], np.float32), (n_strand, 1))
    c2 = np.tile(np.array([1.0, 0.38, 0.80], np.float32), (n_strand, 1))

    n_bars = 14
    per_bar = max(1, n_rungs // n_bars)
    bars, bar_c = [], []
    for b in range(n_bars):
        tb = -2.3 * math.pi + (4.6 * math.pi) * (b / max(1, n_bars - 1))
        yb = -0.48 + 0.96 * (b / max(1, n_bars - 1))
        pA = np.array([0.24 * math.cos(tb), yb, 0.24 * math.sin(tb)], np.float32)
        pB = np.array([0.24 * math.cos(tb + math.pi), yb, 0.24 * math.sin(tb + math.pi)], np.float32)
        u = np.linspace(0.08, 0.92, per_bar)[:, None]
        bars.append((1 - u) * pA + u * pB)
        bar_c.append(np.tile(np.array([1.0, 0.92, 0.65], np.float32), (per_bar, 1)))
    rem = n_rungs - per_bar * n_bars
    if rem > 0:
        bars.append(s1[:rem])
        bar_c.append(c1[:rem])

    pts = np.concatenate([s1, s2] + bars, 0).astype(np.float32)
    col = np.concatenate([c1, c2] + bar_c, 0).astype(np.float32)
    nb = max(20, int(math.sqrt(N) * 0.8))
    band = np.floor((pts[:, 1].max() - pts[:, 1]) / (np.ptp(pts[:, 1]) + 1e-6) * (nb - 1e-3)).astype(int)
    order = np.lexsort((pts[:, 0], band))
    return pts[order], col[order], np.full(len(pts), 0.92, np.float32)


def countdown_points(label, N, rng, tint):
    """Generate a large centered 3D text formation of size N."""
    pts = text_points(label, spacing=0.013, y_center=0.05, max_w=0.65, height=0.58)
    pts = fit_to_n(pts, N, rng)
    col = np.tile(np.array(tint, np.float32), (N, 1))
    bri = np.full(N, 0.96, np.float32)
    return pts, col, bri


# Fireworks
class Fireworks:
    """Particle system for night-sky firework bursts."""

    def __init__(self, W, H, rng, U=None, palette=None):
        self.W, self.H, self.rng = W, H, rng
        self.U = U or W
        self.palette = (np.array(palette, np.float32) / 255) if palette is not None else PALETTE
        self.reset()

    def reset(self):
        self.p = np.zeros((0, 2), np.float32)
        self.v = np.zeros((0, 2), np.float32)
        self.life = np.zeros(0, np.float32)
        self.maxlife = np.zeros(0, np.float32)
        self.g = np.zeros(0, np.float32)
        self.col = np.zeros((0, 3), np.float32)
        self.next_t = FIREWORK_START

    def burst(self, cx, cy):
        r, W = self.rng, self.U
        kind = r.choice(["peony", "ring", "willow", "peony"])
        col = self.palette[r.integers(0, max(1, len(self.palette) - 1))]
        s0 = W * r.uniform(0.17, 0.26)
        if kind == "ring":
            n = 110
            a = np.linspace(0, 2 * np.pi, n, endpoint=False)
            tilt = r.uniform(0.35, 1.0)
            v = np.stack([np.cos(a) * s0, np.sin(a) * s0 * tilt], 1)
            life, g, c = np.full(n, 1.5), np.full(n, W * 0.05), np.tile(col, (n, 1))
        elif kind == "willow":
            n = 170
            a = r.uniform(0, 2 * np.pi, n)
            sp = s0 * r.uniform(0.3, 1.0, n)
            v = np.stack([np.cos(a) * sp, np.sin(a) * sp], 1)
            life, g = r.uniform(2.2, 3.4, n), np.full(n, W * 0.16)
            c = np.tile(np.array([1.0, 0.78, 0.35], np.float32), (n, 1))
        else:
            n = 230
            a = r.uniform(0, 2 * np.pi, n)
            sp = s0 * r.uniform(0.82, 1.0, n)
            v = np.stack([np.cos(a) * sp, np.sin(a) * sp], 1)
            life, g = r.uniform(1.4, 2.1, n), np.full(n, W * 0.07)
            c = np.tile(col, (n, 1))
            c = np.where((r.random(n) < 0.25)[:, None], np.array([1, 1, 1.0]), c)
        self.p = np.concatenate([self.p, np.tile([cx, cy], (n, 1)).astype(np.float32)])
        self.v = np.concatenate([self.v, v.astype(np.float32)])
        self.life = np.concatenate([self.life, life.astype(np.float32)])
        self.maxlife = np.concatenate([self.maxlife, life.astype(np.float32)])
        self.g = np.concatenate([self.g, g.astype(np.float32)])
        self.col = np.concatenate([self.col, c.astype(np.float32)])

    def update(self, t, dt):
        W, H, r = self.W, self.H, self.rng
        while t >= self.next_t:
            zone = r.random()
            if zone < 0.38:
                fx = r.uniform(0.08, 0.30)
            elif zone < 0.76:
                fx = r.uniform(0.70, 0.92)
            else:
                fx = r.uniform(0.30, 0.70)
            fy = r.uniform(0.07, 0.20) if 0.30 < fx < 0.70 else r.uniform(0.08, 0.42)
            self.burst(fx * W, fy * H)
            self.next_t += r.uniform(0.7, 1.7) if t < T_FACE_FORMED else r.uniform(0.9, 1.9)
        if len(self.life):
            self.v *= math.exp(-1.7 * dt)
            self.v[:, 1] += self.g * dt
            self.p += self.v * dt
            self.life -= dt
            alive = self.life > 0
            if not alive.all():
                for k in ("p", "v", "life", "maxlife", "g", "col"):
                    setattr(self, k, getattr(self, k)[alive])

    def draw(self, buf, rad):
        if not len(self.life):
            return
        f = np.clip(self.life / self.maxlife, 0, 1) ** 0.6
        f *= 0.75 + 0.25 * self.rng.random(len(f))
        col = np.clip(self.col * f[:, None] * 255, 0, 255).astype(np.uint8)
        ix, iy = self.p[:, 0].astype(int), self.p[:, 1].astype(int)
        W, H = buf.shape[:2]
        ok = (ix > 1) & (ix < W - 2) & (iy > 1) & (iy < H - 2)
        ix, iy, col = ix[ok], iy[ok], col[ok]
        stamp(buf, ix, iy, col, rad)


def offsets(r):
    if r not in OFFS_CACHE:
        OFFS_CACHE[r] = [
            (dx, dy)
            for dx in range(-r, r + 1)
            for dy in range(-r, r + 1)
            if 0 < dx * dx + dy * dy <= r * r + 1
        ]
    return OFFS_CACHE[r]


def stamp(buf, ix, iy, col, r):
    if r > 0:
        dim = (col * 0.5).astype(np.uint8)
        for dx, dy in offsets(r):
            buf[ix + dx, iy + dy] = dim
    buf[ix, iy] = col


# Show Engine
class Show:
    """Manages drone formations, background, fireworks, and frame rendering."""

    def __init__(self, pg, W, H, photos, args):
        self.pg, self.W, self.H, self.args = pg, W, H, args
        self.U = min(W, H * 9 / 16)
        self.rng = np.random.default_rng(args.seed)
        rng = self.rng

        pts, col, bri, spacing = build_portrait(photos[0], args.drones, args)
        if args.text:
            tp = text_points(args.text, spacing, y_center=pts[:, 1].min() - 0.075)
            tcol = np.tile(np.array([0.85, 0.75, 1.0], np.float32), (len(tp), 1))
            pts = np.concatenate([pts, tp])
            col = np.concatenate([col, tcol])
            bri = np.concatenate([bri, np.full(len(tp), 0.95, np.float32)])
        N = len(pts)
        self.N = N
        print(f"Drones: {N}")

        # Coherent band-ordered mapping from sphere to portrait
        nb = max(20, int(math.sqrt(N) * 0.8))
        band = np.floor((pts[:, 1].max() - pts[:, 1]) / (np.ptp(pts[:, 1]) + 1e-6) * (nb - 1e-3)).astype(int)
        order = np.lexsort((pts[:, 0], band))
        self.face, self.face_col, self.face_bri = pts[order], col[order], bri[order]
        i = np.arange(N) + 0.5
        phi = np.arccos(1 - 2 * i / N)
        th = math.pi * (1 + 5 ** 0.5) * i
        formation = getattr(args, "formation", "sphere")
        if formation == "torus":
            u = 2 * math.pi * ((i * 0.61803398875) % 1.0)
            v = 2 * math.pi * (i / N)
            R_t, r_t = 0.85, 0.34
            sph = np.stack([(R_t + r_t * np.cos(v)) * np.cos(u), r_t * np.sin(v), (R_t + r_t * np.cos(v)) * np.sin(u)], 1)
        elif formation == "galaxy":
            arm = i % 3
            rad = np.sqrt(i / N) * 1.15
            ang = rad * 3.8 + arm * (2 * math.pi / 3) + rng.normal(0, 0.16, N)
            sph = np.stack([rad * np.cos(ang), rng.normal(0, 0.08, N) * (1.25 - 0.7 * rad), rad * np.sin(ang)], 1)
        elif formation == "starburst":
            base_sph = np.stack([np.sin(phi) * np.cos(th), np.cos(phi), np.sin(phi) * np.sin(th)], 1)
            spike = 0.45 + 0.80 * (np.abs(np.sin(5 * phi) * np.cos(5 * th)) ** 1.5)
            sph = base_sph * spike[:, None]
        else:
            sph = np.stack([np.sin(phi) * np.cos(th), np.cos(phi), np.sin(phi) * np.sin(th)], 1)
        sband = np.floor((1 - np.clip(sph[:, 1], -1, 1)) / 2 * (nb - 1e-3)).astype(int)
        az = np.arctan2(sph[:, 0], sph[:, 2])
        self.sph = sph[np.lexsort((az, sband))].astype(np.float32)

        # Build post-sphere stages (optional intro + one or more portraits)
        self.stages = []
        cur_t = T_SPHERE_END
        intro = getattr(args, "intro", "none")
        if intro == "heart":
            hp, hc, hb = heart_points(N, rng)
            self.stages.append({"pts": hp, "col": hc, "bri": hb, "t_start": cur_t, "t_formed": cur_t + 2.4, "t_end": cur_t + 5.0, "shimmer": False})
            cur_t += 5.0
        elif intro == "helix":
            hp, hc, hb = helix_points(N)
            self.stages.append({"pts": hp, "col": hc, "bri": hb, "t_start": cur_t, "t_formed": cur_t + 2.4, "t_end": cur_t + 5.0, "shimmer": False})
            cur_t += 5.0
        elif intro == "countdown":
            for label, tint in [("3", [1.0, 0.85, 0.35]), ("2", [0.40, 0.90, 1.0]), ("1", [1.0, 0.45, 0.78])]:
                cp, cc, cb = countdown_points(label, N, rng, tint)
                self.stages.append({"pts": cp, "col": cc, "bri": cb, "t_start": cur_t, "t_formed": cur_t + 1.2, "t_end": cur_t + 2.0, "shimmer": False})
                cur_t += 2.0

        finale_text = getattr(args, "finale", None)
        hold_s = getattr(args, "hold", 6.5)
        for p_idx, p_path in enumerate(photos):
            if p_idx == 0:
                p_pts, p_col, p_bri = self.face, self.face_col, self.face_bri
            else:
                p_pts, p_col, p_bri, p_sp = build_portrait(p_path, N, args)
                if args.text:
                    tp = text_points(args.text, p_sp, y_center=p_pts[:, 1].min() - 0.075)
                    tcol = np.tile(np.array([0.85, 0.75, 1.0], np.float32), (len(tp), 1))
                    p_pts = np.concatenate([p_pts, tp])
                    p_col = np.concatenate([p_col, tcol])
                    p_bri = np.concatenate([p_bri, np.full(len(tp), 0.95, np.float32)])
                p_pts, p_col, p_bri = fit_to_n(p_pts, N, rng, p_col, p_bri)
            is_last = (p_idx == len(photos) - 1) and not finale_text
            morph_dt = (T_FACE_FORMED - T_FACE_START) if p_idx == 0 else 3.6
            t_formed = cur_t + morph_dt
            t_end = 1e9 if is_last else (t_formed + hold_s)
            self.stages.append({"pts": p_pts, "col": p_col, "bri": p_bri, "t_start": cur_t, "t_formed": t_formed, "t_end": t_end, "shimmer": True})
            cur_t = t_end

        if finale_text:
            fp = text_points(finale_text, spacing=0.011, y_center=0.04, max_w=0.88, height=0.34)
            fp = fit_to_n(fp, N, rng)
            warm_c = np.array(THEMES[getattr(args, "theme", "classic")]["warm"], np.float32)
            fc = np.tile(warm_c, (N, 1)).astype(np.float32)
            fb = np.full(N, 0.96, np.float32)
            self.stages.append({"pts": fp, "col": fc, "bri": fb, "t_start": cur_t, "t_formed": cur_t + 3.2, "t_end": 1e9, "shimmer": True})

        self.ground = np.stack(
            [
                rng.uniform(-0.5, 0.5, N),
                np.full(N, -0.80) + rng.uniform(0, 0.02, N),
                rng.uniform(-0.25, 0.5, N),
            ],
            1,
        ).astype(np.float32)
        d = rng.normal(size=(N, 3))
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        v0 = d * (rng.random((N, 1)) ** (1 / 3)) * np.array([0.52, 0.50, 0.36])
        self.v_r = np.hypot(v0[:, 0], v0[:, 2]).astype(np.float32)
        self.v_th = np.arctan2(v0[:, 2], v0[:, 0]).astype(np.float32)
        self.v_y = v0[:, 1].astype(np.float32)
        self.phase = rng.uniform(0, 2 * np.pi, N).astype(np.float32)

        self.delay_launch = rng.random(N).astype(np.float32)
        self.delay_sphere = rng.random(N).astype(np.float32)
        fx, fy = self.face[:, 0], self.face[:, 1]
        morph = getattr(args, "morph", "top-down")
        if morph == "center-out":
            rn = np.hypot(fx, fy - 0.03)
            rn = rn / (rn.max() + 1e-6)
            base_d = rn
        elif morph == "radial":
            rn = np.hypot(fx, fy - 0.03)
            rn = rn / (rn.max() + 1e-6)
            base_d = 1.0 - rn
        elif morph == "spiral":
            rn = np.hypot(fx, fy - 0.03)
            rn = rn / (rn.max() + 1e-6)
            ang = (np.arctan2(fy - 0.03, fx) + math.pi) / (2 * math.pi)
            base_d = (0.55 * rn + 0.45 * ang) % 1.0
        elif morph == "wave":
            diag = fx + fy
            base_d = (diag - diag.min()) / (np.ptp(diag) + 1e-6)
        else:
            base_d = (fy.max() - fy) / (np.ptp(fy) + 1e-6)
        self.delay_face = (0.74 * base_d + 0.26 * rng.random(N)).astype(np.float32)
        self.curl = float(getattr(args, "curl", 0.35))
        self.arc_launch = (rng.normal(size=(N, 3)) * 0.05).astype(np.float32)
        self.arc_sphere = (rng.normal(size=(N, 3)) * 0.18).astype(np.float32)
        self.arc_face = (rng.normal(size=(N, 3)) * 0.22).astype(np.float32)

        self.theme = THEMES[getattr(args, "theme", "classic")]
        self.warm_col = np.array(self.theme["warm"], np.float32)
        h_lo, h_hi = self.theme["swarm_hue"]
        hue = rng.uniform(h_lo, h_hi, N) % 1.0
        self.swarm_col = self.hsv(hue, 0.38, 1.0)
        self.swarm_col[rng.random(N) < 0.4] = np.array([0.80, 0.90, 1.0], np.float32)

        self.rad = max(1, int(round(self.U / 720 * 1.1)))
        self.trail_d = np.zeros((W, H, 3), np.uint8)
        self.trail_f = np.zeros((W, H, 3), np.uint8)
        self.lut_d = (np.arange(256) * 0.70).astype(np.uint8)
        self.lut_f = (np.arange(256) * 0.90).astype(np.uint8)
        self.fw = Fireworks(W, H, np.random.default_rng(args.seed + 1), self.U, self.theme["fw"])
        self.make_background()
        self.stars_t = rng.uniform(0, 6.28, len(self.stars)).astype(np.float32)

    @staticmethod
    def hsv(h, s, v):
        h6 = (h % 1.0) * 6
        i = h6.astype(int) % 6
        f = h6 - np.floor(h6)
        p, q, t_ = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
        out = np.zeros((len(h), 3), np.float32)
        for k, (r, g, b) in enumerate([(v, t_, p), (q, v, p), (p, v, t_), (p, q, v), (t_, p, v), (v, p, q)]):
            sel = i == k
            out[sel, 0] = np.broadcast_to(r, h.shape)[sel]
            out[sel, 1] = np.broadcast_to(g, h.shape)[sel]
            out[sel, 2] = np.broadcast_to(b, h.shape)[sel]
        return out

    def make_background(self):
        pg, W, H, rng = self.pg, self.W, self.H, self.rng
        y = np.linspace(0, 1, H, dtype=np.float32)[None, :, None]
        top, mid, low = (np.array(c) for c in self.theme["sky"])
        g = np.where(y < 0.6, top + (mid - top) * (y / 0.6), mid + (low - mid) * np.clip((y - 0.6) / 0.4, 0, 1) ** 1.6)
        bg = np.broadcast_to(g, (W, H, 3)).astype(np.float32).copy()
        xx = np.linspace(-1, 1, W, dtype=np.float32)[:, None, None]
        yy = np.linspace(-1, 1, H, dtype=np.float32)[None, :, None]
        bg *= 1 - 0.35 * np.clip(xx ** 2 + yy ** 2 - 0.4, 0, 1)
        self.bg = pg.surfarray.make_surface(np.clip(bg, 0, 255).astype(np.uint8))

        sky = pg.Surface((W, H), pg.SRCALPHA)
        stage = getattr(self.args, "stage", "city")
        if stage == "city":
            x, base = 0, int(H * 0.965)
            while x < W:
                bw = int(rng.uniform(0.035, 0.09) * W)
                bh = int(rng.uniform(0.012, 0.055) * H)
                pg.draw.rect(sky, (2, 2, 6, 255), (x, base - bh, bw, H - base + bh))
                for wy in range(base - bh + 6, base - 4, max(6, int(H * 0.008))):
                    for wx in range(x + 4, x + bw - 4, max(6, int(W * 0.012))):
                        if rng.random() < 0.12:
                            pg.draw.rect(sky, (255, 200, 120, 190), (wx, wy, max(1, W // 360), max(1, W // 360)))
                x += bw + int(rng.uniform(0, 0.01) * W)
            pg.draw.rect(sky, (2, 2, 6, 255), (0, base + int(H * 0.012), W, H))
        elif stage == "mountains":
            for layer_i, (col_m, y_base, amp) in enumerate([((10, 12, 24, 245), 0.91, 0.07), ((4, 5, 12, 255), 0.95, 0.045)]):
                pts_m = [(0, H)]
                steps = 18
                for k in range(steps + 1):
                    mx = int(k * W / steps)
                    my = int(H * (y_base - rng.uniform(0.0, amp)))
                    pts_m.append((mx, my))
                pts_m.append((W, H))
                pg.draw.polygon(sky, col_m, pts_m)
            for k in range(7):
                bx = int(W * (0.14 + k * 0.12))
                by = int(H * 0.968)
                pg.draw.circle(sky, (110, 230, 255, 160), (bx, by), max(2, W // 260))
        elif stage == "lake":
            water_y = int(H * 0.85)
            pg.draw.line(sky, (180, 200, 255, 45), (0, water_y), (W, water_y), 1)
            for ry in range(water_y + 3, H, max(4, H // 140)):
                alpha = int(35 + 45 * ((ry - water_y) / max(1, H - water_y)))
                pg.draw.line(sky, (2, 4, 12, alpha), (0, ry), (W, ry), max(1, H // 420))
        self.skyline = sky

        n = int(W * H / 5200)
        self.stars = np.stack([rng.uniform(2, W - 2, n), rng.uniform(2, H * 0.78, n)], 1).astype(int)
        self.star_b = rng.uniform(25, 120, n).astype(np.float32)

    def vortex(self, t):
        om = 0.55 / (0.22 + self.v_r)
        th = self.v_th + om * t
        c = np.array([0.12 * math.sin(0.5 * t), 0.06 * math.sin(0.37 * t) + 0.02, 0.0], np.float32)
        return np.stack([self.v_r * np.cos(th), self.v_y + 0.04 * np.sin(1.7 * t + self.phase), self.v_r * np.sin(th)], 1) + c

    def sphere(self, t):
        R = 0.355 * (1 + 0.012 * math.sin(2.2 * t))
        a, tl = 0.75 * t, 0.32
        ca, sa, ct, st = math.cos(a), math.sin(a), math.cos(tl), math.sin(tl)
        p = self.sph
        x, z = p[:, 0] * ca + p[:, 2] * sa, -p[:, 0] * sa + p[:, 2] * ca
        y = p[:, 1]
        y2, z2 = y * ct - z * st, y * st + z * ct
        return np.stack([x, y2, z2], 1) * R + np.array([0, 0.03, 0], np.float32)

    @staticmethod
    def blend(A, B, u, delay, arc, span=0.6, curl=0.0):
        e = sstep((u - delay * span) / (1 - span))
        s = np.sin(np.pi * e)[:, None]
        out = A + (B - A) * e[:, None] + arc * s
        if curl:
            dx = B[:, 0] - A[:, 0]
            dz = B[:, 2] - A[:, 2]
            out = out + np.stack([-dz, np.zeros_like(dx), dx], 1) * (curl * s)
        return out, e

    def positions_and_style(self, t):
        if t < T_LAUNCH:
            P, _ = self.blend(self.ground, self.vortex(t), t / T_LAUNCH, self.delay_launch, self.arc_launch, 0.7)
            return P, None, 0.0, False, 0.0
        if t < T_SPHERE_START:
            return self.vortex(t), None, 0.0, False, 0.0
        if t < T_SPHERE_FORMED:
            P, _ = self.blend(
                self.vortex(t),
                self.sphere(t),
                (t - T_SPHERE_START) / (T_SPHERE_FORMED - T_SPHERE_START),
                self.delay_sphere,
                self.arc_sphere,
                curl=0.5 * self.curl,
            )
            return P, None, 0.0, False, 0.0
        if t < T_SPHERE_END:
            return self.sphere(t), None, 0.0, False, 0.0

        for idx, st in enumerate(self.stages):
            if t < st["t_end"]:
                if t < st["t_formed"]:
                    prev_pts = self.sphere(t) if idx == 0 else self.stages[idx - 1]["pts"]
                    u = (t - st["t_start"]) / max(1e-3, st["t_formed"] - st["t_start"])
                    P, _ = self.blend(prev_pts, st["pts"], u, self.delay_face, self.arc_face, 0.65, curl=self.curl)
                    tw = sstep((t - st["t_start"] - 0.5) / max(1e-3, st["t_formed"] - st["t_start"]))
                    prev_col = self.warm_col if idx == 0 else self.stages[idx - 1]["col"]
                    prev_bri = 1.0 if idx == 0 else self.stages[idx - 1]["bri"]
                    col = prev_col + (st["col"] - prev_col) * tw
                    bri = prev_bri + (st["bri"] - prev_bri) * tw
                    return P, (col, bri), 1.0, False, 0.0
                P = st["pts"] + 0.0015 * np.stack(
                    [np.sin(2 * t + self.phase), np.cos(2.3 * t + self.phase * 2), np.zeros(self.N)],
                    1,
                )
                return P, (st["col"], st["bri"]), 1.0, st["shimmer"], st["t_formed"]
        st = self.stages[-1]
        return st["pts"], (st["col"], st["bri"]), 1.0, st["shimmer"], st["t_formed"]

    def render(self, t, dt):
        pg, W, H, U = self.pg, self.W, self.H, self.U
        P, st_style, _, do_shimmer, t_formed = self.positions_and_style(t)

        sway = sstep((t - T_FACE_START - 1.5) / 4.0)
        yaw = 0.17 * math.sin(0.55 * (t - T_FACE_START)) * sway + 0.05 * math.sin(0.4 * t)
        pitch = 0.04 * math.sin(0.43 * t) * sway
        cy_, sy_ = math.cos(yaw), math.sin(yaw)
        x = P[:, 0] * cy_ + P[:, 2] * sy_
        z = -P[:, 0] * sy_ + P[:, 2] * cy_
        y = P[:, 1] * math.cos(pitch) - z * math.sin(pitch)
        z = P[:, 1] * math.sin(pitch) + z * math.cos(pitch)
        k = CAM_D / (CAM_D + z)
        sx, sy = W * 0.5 + x * k * U, H * 0.47 - y * k * U

        ww = sstep((t - 7.5) / 2.5)
        c = self.swarm_col + (self.warm_col - self.swarm_col) * ww
        bri = np.ones(self.N, np.float32)
        if st_style is not None:
            c, bri = st_style
        bri = bri * (0.86 + 0.14 * np.sin(t * 6.0 + self.phase * 3))
        bri = bri * (1 - 0.40 * np.clip((z + 0.4) / 0.8, 0, 1))
        launch_fade = np.clip(t / 0.6, 0, 1)
        if do_shimmer and t > t_formed:
            shimmer_mode = getattr(self.args, "shimmer", "down")
            if shimmer_mode == "radial":
                rr = ((t - t_formed) % 4.5) * 0.25
                dist = np.hypot(P[:, 0], P[:, 1] - 0.03)
                bri = bri * (1 + 0.36 * np.exp(-((dist - rr) / 0.08) ** 2))
            elif shimmer_mode == "wave":
                wp = -0.8 + ((t - t_formed) % 5.0) * 0.36
                diag = (P[:, 0] + P[:, 1]) * 0.707
                bri = bri * (1 + 0.34 * np.exp(-((diag - wp) / 0.09) ** 2))
            else:
                wy = 0.75 - ((t - t_formed) % 5.5) * 0.42
                bri = bri * (1 + 0.32 * np.exp(-((P[:, 1] - wy) / 0.09) ** 2))
        col = np.clip(c * bri[:, None] * 255 * launch_fade, 0, 255).astype(np.uint8)

        ix, iy = sx.astype(np.int32), sy.astype(np.int32)
        r = self.rad
        ok = (ix > r) & (ix < W - r - 1) & (iy > r) & (iy < H - r - 1)
        order = np.argsort(-z[ok])
        ixo, iyo, colo = ix[ok][order], iy[ok][order], col[ok][order]
        dots = np.zeros((W, H, 3), np.uint8)
        stamp(dots, ixo, iyo, colo, r)

        self.fw.update(t, dt)
        fwb = np.zeros((W, H, 3), np.uint8)
        self.fw.draw(fwb, r)
        tw_s = (0.55 + 0.45 * np.sin(t * 2.0 + self.stars_t)) * self.star_b
        sc = np.stack([tw_s, tw_s, tw_s * 1.1], 1).clip(0, 255).astype(np.uint8)
        fwb[self.stars[:, 0], self.stars[:, 1]] = np.maximum(fwb[self.stars[:, 0], self.stars[:, 1]], sc)

        self.trail_d = np.maximum(self.lut_d[self.trail_d], dots)
        self.trail_f = np.maximum(self.lut_f[self.trail_f], fwb)
        comp = np.maximum(self.trail_d, self.trail_f)

        layer = pg.surfarray.make_surface(comp)
        out = self.bg.copy()
        out.blit(layer, (0, 0), special_flags=pg.BLEND_RGB_ADD)
        for div, gain in ((5, 125), (14, 150)):
            sm = pg.transform.smoothscale(layer, (max(2, W // div), max(2, H // div)))
            bg_ = pg.transform.smoothscale(sm, (W, H))
            bg_.fill((gain, gain, gain), special_flags=pg.BLEND_RGB_MULT)
            out.blit(bg_, (0, 0), special_flags=pg.BLEND_RGB_ADD)
        if getattr(self.args, "stage", "city") == "lake":
            water_y = int(H * 0.85)
            water_h = min(water_y, H - water_y)
            ref = pg.transform.flip(out.subsurface((0, water_y - water_h, W, water_h)), False, True)
            ref.set_alpha(90)
            out.blit(ref, (0, water_y))
        out.blit(self.skyline, (0, 0))
        return out


# Run Modes
def run_export(show, args, audio):
    """Render frames directly to an H.264 MP4 via ffmpeg."""
    ff = find_ffmpeg()
    if not ff:
        sys.exit("Video export needs ffmpeg. Run: pip install imageio-ffmpeg (or install ffmpeg)")
    W, H, fps = show.W, show.H, args.fps
    cmd = [
        ff, "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(fps), "-i", "-",
    ]
    if audio:
        cmd += ["-i", audio, "-map", "0:v", "-map", "1:a", "-af", "apad", "-c:a", "aac", "-b:a", "192k"]
    cmd += [
        "-t", str(args.duration), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", args.export,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(args.duration * fps)
    t0 = time.monotonic()
    for f in range(n):
        surf = show.render(f / fps, 1 / fps)
        proc.stdin.write(show.pg.image.tostring(surf, "RGB"))
        if f % 15 == 0 or f == n - 1:
            pct = f * 100 // n
            eta_s = ""
            if f > 0:
                rem = int((time.monotonic() - t0) * (n - f) / f)
                eta_s = f"  ETA {rem // 60:02d}:{rem % 60:02d}"
            print(f"\r  rendering {pct:3d}%{eta_s}   ", end="", flush=True)
    proc.stdin.close()
    proc.wait()
    elapsed = time.monotonic() - t0
    print(f"\r  done -> {args.export} ({elapsed:.1f}s)          ")


def run_live(pg, show, args, audio):
    """Run interactive pygame window loop."""
    W, H = show.W, show.H
    screen = pg.display.set_mode((W, H), pg.SCALED | pg.RESIZABLE)
    pg.display.set_caption("Drone Show  |  SPACE pause  |  R restart  |  F fullscreen  |  S screenshot  |  ESC quit")
    clock = pg.time.Clock()
    music = False
    if audio:
        try:
            pg.mixer.init()
            pg.mixer.music.load(audio)
            pg.mixer.music.play(-1)
            music = True
        except Exception as e:
            print(f"[!] could not play audio: {e}")
    t, paused, shot = 0.0, False, 0
    while True:
        dt = min(clock.tick(60) / 1000.0, 0.05)
        for e in pg.event.get():
            if e.type == pg.QUIT or (e.type == pg.KEYDOWN and e.key == pg.K_ESCAPE):
                return
            if e.type == pg.KEYDOWN:
                if e.key == pg.K_SPACE:
                    paused = not paused
                    if music:
                        (pg.mixer.music.pause if paused else pg.mixer.music.unpause)()
                elif e.key == pg.K_r:
                    t = 0.0
                    show.fw.reset()
                    show.trail_d[:] = 0
                    show.trail_f[:] = 0
                    if music:
                        pg.mixer.music.play(-1)
                elif e.key == pg.K_f:
                    pg.display.toggle_fullscreen()
                elif e.key == pg.K_s:
                    name = os.path.join(HERE, f"screenshot_{shot:02d}.png")
                    pg.image.save(screen, name)
                    shot += 1
                    print("saved", name)
        if not paused:
            t += dt
            if args.loop and t > args.loop_after:
                t = 0.0
                show.fw.reset()
        surf = show.render(t, 0 if paused else dt)
        screen.blit(surf, (0, 0))
        pg.display.flip()


def main():
    ap = argparse.ArgumentParser(description="Photo -> drone light show animation")
    ap.add_argument("--photo", nargs="+", help="path(s) to photo(s) (default: newest image in this folder)")
    ap.add_argument("--hold", type=float, default=6.5, help="seconds to hold each portrait when using multiple photos")
    ap.add_argument("--drones", type=int, default=None, help="number of drones/dots (default 7000, or 4500 with --preset fast)")
    ap.add_argument("--preset", choices=["normal", "fast"], default="normal", help="render preset: fast uses 720x1280 & 4500 drones")
    ap.add_argument("--export", metavar="OUT.mp4|OUT.html", help="render to a video file (.mp4) or interactive web page (.html)")
    ap.add_argument("--duration", type=float, default=28.0, help="seconds to render when exporting")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--size", default=None, help="WxH, e.g. 1280x720 (wide) or 720x1280 (tall)")
    ap.add_argument("--text", help='optional caption made of drones under the portrait, e.g. --text "HELLO"')
    ap.add_argument("--color", choices=["warm", "photo", "white"], default="warm", help="drone colours on the portrait")
    ap.add_argument(
        "--bg",
        choices=["auto", "ai", "keep"],
        default="auto",
        help="background removal: auto (simple), ai (needs 'pip install rembg'), keep (use whole photo)",
    )
    ap.add_argument("--dark-cut", type=float, default=16, help="%% of darkest pixels left empty (0-60). Higher = more contrast")
    ap.add_argument("--invert", action="store_true", help="use if your photo has a bright background / dark subject looks wrong")
    ap.add_argument("--music", help="audio file to play (default: any mp3/wav in this folder)")
    ap.add_argument("--no-music", action="store_true")
    ap.add_argument("--loop", action="store_true", help="restart automatically (live mode)")
    ap.add_argument("--loop-after", type=float, default=40.0)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--intro", choices=["none", "countdown", "heart", "helix"], default="none", help="optional 3D formation before the portrait")
    ap.add_argument("--theme", choices=list(THEMES.keys()), default="classic", help="color theme for sky, swarm, and fireworks")
    ap.add_argument("--shimmer", choices=["down", "radial", "wave"], default="down", help="portrait shimmer animation style")
    ap.add_argument("--morph", choices=["top-down", "center-out", "radial", "spiral", "wave"], default="top-down", help="portrait reveal pattern")
    ap.add_argument("--curl", type=float, default=0.35, help="orbital curl strength during transitions (0 = straight)")
    ap.add_argument("--formation", choices=["sphere", "torus", "galaxy", "starburst"], default="sphere", help="3D pre-portrait formation")
    ap.add_argument("--stage", choices=["city", "lake", "mountains", "none"], default="city", help="horizon environment style")
    ap.add_argument("--finale", default=None, help='optional full-screen 3D drone message at the end, e.g. --finale "THANK YOU"')
    ap.add_argument("--serve", action="store_true", help="start local Web Studio UI to configure and preview shows")
    ap.add_argument("--port", type=int, default=8000, help="port for --serve Web Studio (default 8000)")
    args = ap.parse_args()

    if args.serve:
        from studio import run_studio
        run_studio(args.port)
        return

    if args.export:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        os.environ["SDL_AUDIODRIVER"] = "dummy"
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    try:
        import pygame as pg
    except ImportError:
        sys.exit("pygame is missing. Run: pip install -r requirements.txt")
    pg.init()

    if args.drones is None:
        args.drones = 4500 if args.preset == "fast" else 7000

    if args.size:
        W, H = (int(v) for v in args.size.lower().split("x"))
    elif args.export:
        W, H = (720, 1280) if args.preset == "fast" else (1080, 1920)
    else:
        try:
            dh = pg.display.get_desktop_sizes()[0][1]
        except Exception:
            dh = 1000
        H = min(1280, int(dh * 0.88))
        if WINDOW_ASPECT > 1:
            H = min(H, 720)
        W = int(H * WINDOW_ASPECT)
    W, H = W // 2 * 2, H // 2 * 2
    if args.export:
        pg.display.set_mode((1, 1))

    photos = find_photo(args.photo)
    print("Photo(s):", ", ".join(os.path.basename(p) for p in photos))
    show = Show(pg, W, H, photos, args)
    if len(photos) > 1 or args.intro != "none" or args.finale:
        args.duration = max(args.duration, show.stages[-1]["t_formed"] + 6.0)
    audio = None if args.no_music else find_audio(args.music)
    if audio:
        print("Music:", os.path.basename(audio))

    if args.export:
        if args.export.lower().endswith((".html", ".htm")):
            from web_export import export_html
            timeline = {
                "T_LAUNCH": T_LAUNCH,
                "T_VORTEX_END": T_VORTEX_END,
                "T_SPHERE_START": T_SPHERE_START,
                "T_SPHERE_FORMED": T_SPHERE_FORMED,
                "T_SPHERE_END": T_SPHERE_END,
                "T_FACE_START": T_FACE_START,
                "T_FACE_FORMED": T_FACE_FORMED,
                "FIREWORK_START": FIREWORK_START,
                "CAM_D": CAM_D,
            }
            export_html(show, args, audio, timeline, THEMES)
        else:
            run_export(show, args, audio)
    else:
        run_live(pg, show, args, audio)
    pg.quit()


if __name__ == "__main__":
    main()
