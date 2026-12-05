"""Self-contained interactive HTML5 Canvas exporter for Drone Show."""
import base64
import json
import mimetypes
import os
import numpy as np


def _b64_f32(arr):
    return base64.b64encode(np.ascontiguousarray(arr, dtype="<f4").tobytes()).decode("ascii")


def _b64_u8(arr):
    return base64.b64encode(np.ascontiguousarray(arr, dtype=np.uint8).tobytes()).decode("ascii")


def _audio_data_uri(path):
    if not path or not os.path.isfile(path):
        return None
    mime, _ = mimetypes.guess_type(path)
    if not mime:
        mime = "audio/mpeg"
    with open(path, "rb") as f:
        data = base64.b64encode(f.read()).decode("ascii")
    return f"data:{mime};base64,{data}"


def export_html(show, args, audio, timeline, themes=None):
    """Export the drone show as a standalone interactive HTML file."""
    print("  packing interactive HTML...", end="", flush=True)

    stages_payload = [
        {
            "pts": _b64_f32(st["pts"]),
            "col": _b64_u8(np.clip(st["col"] * 255, 0, 255)),
            "bri": _b64_u8(np.clip(st["bri"] * 255, 0, 255)),
            "tStart": float(st["t_start"]),
            "tFormed": float(st["t_formed"]),
            "tEnd": float(st["t_end"]) if st["t_end"] < 1e8 else 1e9,
            "shimmer": bool(st["shimmer"]),
        }
        for st in show.stages
    ]

    payload = {
        "N": int(show.N),
        "W": int(show.W),
        "H": int(show.H),
        "duration": float(args.duration),
        "seed": int(args.seed),
        "loop": bool(args.loop),
        "tl": timeline,
        "theme": show.theme,
        "themeName": getattr(args, "theme", "classic"),
        "themes": themes or {getattr(args, "theme", "classic"): show.theme},
        "shimmerMode": getattr(args, "shimmer", "down"),
        "curl": float(getattr(args, "curl", 0.35)),
        "stage": getattr(args, "stage", "city"),
        "formation": getattr(args, "formation", "sphere"),
        "morph": getattr(args, "morph", "top-down"),
        "intro": getattr(args, "intro", "none"),
        "colorMode": getattr(args, "color", "warm"),
        "darkCut": float(getattr(args, "dark_cut", 16)),
        "bgMode": getattr(args, "bg", "auto"),
        "invert": bool(getattr(args, "invert", False)),
        "finale": getattr(args, "finale", "") or "",
        "caption": getattr(args, "text", "") or "",
        "hold": float(getattr(args, "hold", 6.5)),
        "studioMode": True,
        "stages": stages_payload,
        "sph": _b64_f32(show.sph),
        "ground": _b64_f32(show.ground),
        "swarmCol": _b64_u8(np.clip(show.swarm_col * 255, 0, 255)),
        "vR": _b64_f32(show.v_r),
        "vTh": _b64_f32(show.v_th),
        "vY": _b64_f32(show.v_y),
        "phase": _b64_f32(show.phase),
        "delayLaunch": _b64_f32(show.delay_launch),
        "delaySphere": _b64_f32(show.delay_sphere),
        "delayFace": _b64_f32(show.delay_face),
        "arcLaunch": _b64_f32(show.arc_launch),
        "arcSphere": _b64_f32(show.arc_sphere),
        "arcFace": _b64_f32(show.arc_face),
    }

    audio_uri = _audio_data_uri(audio)
    data_json = json.dumps(payload, separators=(",", ":"))

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
<title>Drone Show — Interactive Preview</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 100%; height: 100%;
    background: #03040c;
    color: #eef2ff;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    overflow: hidden;
    user-select: none;
  }}
  #stage {{
    position: relative;
    width: 100%; height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #03040c;
  }}
  canvas {{
    max-width: 100%;
    max-height: 100%;
    object-fit: contain;
    display: block;
    box-shadow: 0 0 60px rgba(0,0,0,0.85);
    cursor: pointer;
  }}
  #hud {{
    position: fixed;
    left: 50%;
    bottom: 18px;
    transform: translateX(-50%);
    width: min(720px, calc(100vw - 24px));
    background: rgba(10, 12, 26, 0.78);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 14px;
    padding: 10px 14px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    transition: opacity 0.25s ease, transform 0.25s ease;
    z-index: 10;
  }}
  #hud.hidden {{
    opacity: 0;
    pointer-events: none;
    transform: translate(-50%, 16px);
  }}
  .row {{
    display: flex;
    align-items: center;
    gap: 8px;
    flex-wrap: wrap;
  }}
  button, select {{
    background: rgba(255, 255, 255, 0.08);
    color: #eef2ff;
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 8px;
    padding: 6px 11px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    transition: background 0.15s ease, border-color 0.15s ease;
  }}
  select option {{ background: #0d1022; color: #eef2ff; }}
  button:hover, select:hover {{ background: rgba(255, 255, 255, 0.16); }}
  button.active {{
    background: rgba(96, 165, 250, 0.28);
    border-color: rgba(147, 197, 253, 0.65);
  }}
  #scrub {{
    flex: 1;
    min-width: 120px;
    accent-color: #93c5fd;
    cursor: pointer;
  }}
  #time {{
    font-variant-numeric: tabular-nums;
    font-size: 12px;
    color: #cbd5e1;
    min-width: 84px;
    text-align: right;
  }}
  .hints {{
    font-size: 11px;
    color: rgba(203, 213, 225, 0.7);
    display: flex;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 6px;
  }}
  #wakeBtn {{
    position: fixed;
    right: 14px;
    bottom: 14px;
    z-index: 9;
    opacity: 0;
    pointer-events: none;
    transition: opacity 0.2s ease;
  }}
  #wakeBtn.visible {{
    opacity: 0.75;
    pointer-events: auto;
  }}
  #drawer {{
    position: fixed;
    top: 16px;
    right: 16px;
    width: min(360px, calc(100vw - 32px));
    max-height: calc(100vh - 130px);
    overflow-y: auto;
    background: rgba(10, 14, 30, 0.90);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-radius: 14px;
    padding: 14px;
    display: flex;
    flex-direction: column;
    gap: 10px;
    z-index: 20;
    transition: opacity 0.2s ease, transform 0.2s ease;
  }}
  #drawer.hidden {{
    opacity: 0;
    pointer-events: none;
    transform: translateY(-10px);
  }}
  .d-head {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 14px;
    font-weight: 700;
  }}
  .d-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
  }}
  .d-field {{
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 11px;
    color: #cbd5e1;
    font-weight: 600;
  }}
  .d-field.full {{ grid-column: 1 / -1; }}
  .d-field input[type="text"], .d-field select {{
    width: 100%;
    background: rgba(255, 255, 255, 0.08);
    color: #eef2ff;
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-radius: 7px;
    padding: 5px 8px;
    font-size: 12px;
  }}
  .d-check {{
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    color: #e2e8f0;
    cursor: pointer;
  }}
  .d-actions {{
    display: flex;
    gap: 8px;
    flex-wrap: wrap;
    padding-top: 4px;
    border-top: 1px solid rgba(255, 255, 255, 0.12);
  }}
  .d-actions button {{ flex: 1; font-size: 12px; padding: 7px 8px; }}
  .btn-accent {{
    background: rgba(59, 130, 246, 0.35);
    border-color: rgba(147, 197, 253, 0.6);
  }}
</style>
</head>
<body>
<div id="stage">
  <canvas id="cv"></canvas>
</div>

<div id="drawer" class="hidden">
  <div class="d-head">
    <span>Show Studio Settings</span>
    <button id="btnCloseDrawer" style="padding:3px 8px;font-size:12px;">Close</button>
  </div>
  <div class="d-grid">
    <div class="d-field full" style="flex-direction:row;gap:6px;">
      <button id="btnPhoto2" style="flex:1;">Upload Photo</button>
      <button id="btnMusic" style="flex:1;">Upload Music</button>
      <button id="btnClearMusic" style="display:none;padding:6px 8px;" title="Remove custom music">X</button>
      <input id="musicInput" type="file" accept="audio/*" style="display:none;" />
    </div>
    <label class="d-field">Theme <select id="dTheme"></select></label>
    <label class="d-field">Formation
      <select id="dFormation">
        <option value="sphere">Sphere</option>
        <option value="torus">Torus</option>
        <option value="galaxy">Galaxy</option>
        <option value="starburst">Starburst</option>
      </select>
    </label>
    <label class="d-field">Morph Pattern
      <select id="dMorph">
        <option value="top-down">Top-Down</option>
        <option value="center-out">Center-Out</option>
        <option value="radial">Radial</option>
        <option value="spiral">Spiral</option>
        <option value="wave">Wave</option>
      </select>
    </label>
    <label class="d-field">Shimmer
      <select id="dShimmer">
        <option value="down">Down</option>
        <option value="radial">Radial</option>
        <option value="wave">Wave</option>
      </select>
    </label>
    <label class="d-field">Stage
      <select id="dStage">
        <option value="city">City</option>
        <option value="lake">Lake</option>
        <option value="mountains">Mountains</option>
        <option value="none">None</option>
      </select>
    </label>
    <label class="d-field">Intro
      <select id="dIntro">
        <option value="none">None</option>
        <option value="countdown">Countdown 3-2-1</option>
        <option value="heart">3D Heart</option>
        <option value="helix">DNA Helix</option>
      </select>
    </label>
    <label class="d-field">Drone Colors
      <select id="dColor">
        <option value="warm">Warm</option>
        <option value="photo">Photo</option>
        <option value="white">White</option>
      </select>
    </label>
    <label class="d-field">Background
      <select id="dBg">
        <option value="auto">Auto Cutout</option>
        <option value="keep">Keep Full</option>
      </select>
    </label>
    <label class="d-field">Curl (<span id="lblCurl">0.35</span>)
      <input id="dCurl" type="range" min="0" max="80" value="35" />
    </label>
    <label class="d-field">Contrast (<span id="lblCut">16</span>%)
      <input id="dCut" type="range" min="0" max="50" value="16" />
    </label>
    <label class="d-check" style="align-self:end;padding-bottom:4px;">
      <input id="dInvert" type="checkbox" /> Invert Brightness
    </label>
    <label class="d-field full">Finale Message (optional)
      <input id="dFinale" type="text" placeholder="e.g. THANK YOU" />
    </label>
  </div>
  <div class="d-actions">
    <button id="btnRecVideo" class="btn-accent" title="Record and download video">Export Video</button>
    <button id="btnExportHtml" class="btn-accent" title="Download standalone customized HTML">Export HTML</button>
    <button id="btnResetDefaults" title="Reset all adjustments and clear saved settings">Reset Defaults</button>
  </div>
  <div id="exportStatus" style="font-size:11px;color:#93c5fd;display:none;"></div>
</div>

<div id="hud">
  <div class="row">
    <button id="btnPlay" title="Play / Pause (Space)">Pause</button>
    <button id="btnRestart" title="Restart (R)">Restart</button>
    <input id="scrub" type="range" min="0" max="1000" value="0" />
    <span id="time">00:00 / 00:00</span>
  </div>
  <div class="row">
    <button id="btnLoop" title="Toggle Loop (L)">Loop: Off</button>
    <button id="btnShot" title="Save Screenshot (S)">Screenshot</button>
    <button id="btnCam" title="Reset Camera (C)">Reset Cam</button>
    <button id="btnFull" title="Toggle Fullscreen (F)">Fullscreen</button>
    <button id="btnMute" title="Mute / Unmute (M)" style="display:none;">Mute</button>
    <button id="btnPhoto" title="Load a different photo in browser">Load Photo</button>
    <input id="fileInput" type="file" accept="image/*" style="display:none;" />
    <button id="btnSettings" class="btn-accent" title="Customize Show (G)">Settings</button>
    <button id="btnHide" title="Hide Controls (H)">Hide HUD</button>
  </div>
  <div class="hints">
    <span>Space: Play/Pause &bull; Drag/Pinch: 3D Orbit &amp; Zoom &bull; G: Settings</span>
    <span>R: Restart &bull; C: Reset Cam &bull; S: Shot &bull; F: Fullscreen &bull; H: Hide HUD</span>
  </div>
</div>
<button id="wakeBtn" title="Show Controls (H)">Show HUD</button>

<script>
(() => {{
  const D = {data_json};
  const AUDIO_URI = {json.dumps(audio_uri)};

  function b64ToF32(b64) {{
    const bin = atob(b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new Float32Array(bytes.buffer);
  }}
  function b64ToU8(b64) {{
    const bin = atob(b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return bytes;
  }}

  const N = D.N, W = D.W, H = D.H, U = Math.min(W, H * 9 / 16);
  const tl = D.tl;
  const stages = D.stages.map(s => ({{
    pts: b64ToF32(s.pts),
    col: b64ToU8(s.col),
    bri: b64ToU8(s.bri),
    tStart: s.tStart,
    tFormed: s.tFormed,
    tEnd: s.tEnd,
    shimmer: s.shimmer,
  }}));
  const sph = b64ToF32(D.sph);
  const ground = b64ToF32(D.ground);
  const swarmCol = b64ToU8(D.swarmCol);
  const vR = b64ToF32(D.vR);
  const vTh = b64ToF32(D.vTh);
  const vY = b64ToF32(D.vY);
  const phase = b64ToF32(D.phase);
  const dLaunch = b64ToF32(D.delayLaunch);
  const dSphere = b64ToF32(D.delaySphere);
  const dFace = b64ToF32(D.delayFace);
  const aLaunch = b64ToF32(D.arcLaunch);
  const aSphere = b64ToF32(D.arcSphere);
  const aFace = b64ToF32(D.arcFace);

  const cv = document.getElementById("cv");
  cv.width = W; cv.height = H;
  const ctx = cv.getContext("2d", {{ alpha: false }});

  // Offscreen layers for background, skyline, and drone trails
  const bgCv = document.createElement("canvas");
  bgCv.width = W; bgCv.height = H;
  const bgCtx = bgCv.getContext("2d");

  const skyCv = document.createElement("canvas");
  skyCv.width = W; skyCv.height = H;
  const skyCtx = skyCv.getContext("2d");

  const trailCv = document.createElement("canvas");
  trailCv.width = W; trailCv.height = H;
  const trailCtx = trailCv.getContext("2d");

  // Deterministic PRNG for stars, skyline, fireworks
  function mulberry32(a) {{
    return function() {{
      let t = a += 0x6D2B79F5;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    }};
  }}
  const rng = mulberry32(D.seed);

  let activeTheme = D.theme;
  let activeThemeName = D.themeName || "classic";
  let activeShimmer = D.shimmerMode || "down";
  let activeStage = D.stage || "city";
  let activeFormation = D.formation || "sphere";
  let activeMorph = D.morph || "top-down";
  let activeIntro = D.intro || "none";
  let activeColor = D.colorMode || "warm";
  let activeDarkCut = D.darkCut != null ? D.darkCut : 16;
  let activeBg = D.bgMode || "auto";
  let activeInvert = Boolean(D.invert);
  let activeCurl = D.curl != null ? D.curl : 0.35;
  let activeFinale = D.finale || "";
  let totalDuration = D.duration;
  let customAudioUri = AUDIO_URI;
  let FW_PAL = activeTheme.fw;

  function rebuildBg() {{
    const [topC, midC, lowC] = activeTheme.sky;
    const grad = bgCtx.createLinearGradient(0, 0, 0, H);
    grad.addColorStop(0.0, `rgb(${{topC[0]}}, ${{topC[1]}}, ${{topC[2]}})`);
    grad.addColorStop(0.6, `rgb(${{midC[0]}}, ${{midC[1]}}, ${{midC[2]}})`);
    grad.addColorStop(1.0, `rgb(${{lowC[0]}}, ${{lowC[1]}}, ${{lowC[2]}})`);
    bgCtx.fillStyle = grad;
    bgCtx.fillRect(0, 0, W, H);
    const vig = bgCtx.createRadialGradient(W * 0.5, H * 0.5, Math.min(W, H) * 0.3, W * 0.5, H * 0.5, Math.max(W, H) * 0.78);
    vig.addColorStop(0, "rgba(0,0,0,0)");
    vig.addColorStop(1, "rgba(0,0,0,0.42)");
    bgCtx.fillStyle = vig;
    bgCtx.fillRect(0, 0, W, H);
  }}

  function rebuildStage(stageMode) {{
    skyCtx.clearRect(0, 0, W, H);
    const sRng = mulberry32(D.seed + 77);
    if (stageMode === "city") {{
      let x = 0;
      const base = Math.floor(H * 0.965);
      while (x < W) {{
        const bw = Math.floor((0.035 + sRng() * 0.055) * W);
        const bh = Math.floor((0.012 + sRng() * 0.043) * H);
        skyCtx.fillStyle = "rgb(2, 2, 6)";
        skyCtx.fillRect(x, base - bh, bw, H - base + bh);
        const stepY = Math.max(6, Math.floor(H * 0.008));
        const stepX = Math.max(6, Math.floor(W * 0.012));
        const ws = Math.max(1, Math.floor(W / 360));
        skyCtx.fillStyle = "rgba(255, 200, 120, 0.75)";
        for (let wy = base - bh + 6; wy < base - 4; wy += stepY) {{
          for (let wx = x + 4; wx < x + bw - 4; wx += stepX) {{
            if (sRng() < 0.12) skyCtx.fillRect(wx, wy, ws, ws);
          }}
        }}
        x += bw + Math.floor(sRng() * 0.01 * W);
      }}
      skyCtx.fillStyle = "rgb(2, 2, 6)";
      skyCtx.fillRect(0, base + Math.floor(H * 0.012), W, H);
    }} else if (stageMode === "mountains") {{
      const layers = [
        ["rgba(10, 12, 24, 0.96)", 0.91, 0.07],
        ["rgba(4, 5, 12, 1.0)", 0.95, 0.045],
      ];
      for (const [colM, yBase, amp] of layers) {{
        skyCtx.fillStyle = colM;
        skyCtx.beginPath();
        skyCtx.moveTo(0, H);
        const steps = 18;
        for (let k = 0; k <= steps; k++) {{
          skyCtx.lineTo((k * W) / steps, H * (yBase - sRng() * amp));
        }}
        skyCtx.lineTo(W, H);
        skyCtx.closePath();
        skyCtx.fill();
      }}
      skyCtx.fillStyle = "rgba(110, 230, 255, 0.65)";
      const rB = Math.max(2, W / 260);
      for (let k = 0; k < 7; k++) {{
        skyCtx.beginPath();
        skyCtx.arc(W * (0.14 + k * 0.12), H * 0.968, rB, 0, Math.PI * 2);
        skyCtx.fill();
      }}
    }} else if (stageMode === "lake") {{
      const waterY = Math.floor(H * 0.85);
      skyCtx.fillStyle = "rgba(180, 200, 255, 0.18)";
      skyCtx.fillRect(0, waterY, W, 1);
      const stepR = Math.max(4, Math.floor(H / 140));
      for (let ry = waterY + 3; ry < H; ry += stepR) {{
        const a = 0.14 + 0.18 * ((ry - waterY) / Math.max(1, H - waterY));
        skyCtx.fillStyle = `rgba(2, 4, 12, ${{a.toFixed(2)}})`;
        skyCtx.fillRect(0, ry, W, Math.max(1, Math.floor(H / 420)));
      }}
    }}
  }}

  rebuildBg();
  rebuildStage(activeStage);

  // Stars
  const starN = Math.floor(W * H / 5200);
  const starX = new Float32Array(starN);
  const starY = new Float32Array(starN);
  const starB = new Float32Array(starN);
  const starT = new Float32Array(starN);
  for (let i = 0; i < starN; i++) {{
    starX[i] = 2 + rng() * (W - 4);
    starY[i] = 2 + rng() * (H * 0.78 - 2);
    starB[i] = 25 + rng() * 95;
    starT[i] = rng() * 6.28;
  }}

  // Fireworks
  const fwRng = mulberry32(D.seed + 1);
  let fwParts = [];
  let fwNextT = tl.FIREWORK_START;

  function fwBurst(cx, cy) {{
    const kinds = ["peony", "ring", "willow", "peony"];
    const kind = kinds[Math.floor(fwRng() * kinds.length)];
    if (typeof playFwSound === "function") playFwSound(cx);
    const col = FW_PAL[Math.floor(fwRng() * FW_PAL.length)];
    const s0 = U * (0.17 + fwRng() * 0.09);
    if (kind === "ring") {{
      const n = 110, tilt = 0.35 + fwRng() * 0.65;
      for (let i = 0; i < n; i++) {{
        const a = (i / n) * Math.PI * 2;
        fwParts.push({{ x: cx, y: cy, vx: Math.cos(a) * s0, vy: Math.sin(a) * s0 * tilt, life: 1.5, max: 1.5, g: U * 0.05, c: col }});
      }}
    }} else if (kind === "willow") {{
      const n = 170;
      for (let i = 0; i < n; i++) {{
        const a = fwRng() * Math.PI * 2, sp = s0 * (0.3 + fwRng() * 0.7);
        const life = 2.2 + fwRng() * 1.2;
        fwParts.push({{ x: cx, y: cy, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, life, max: life, g: U * 0.16, c: [255, 199, 89] }});
      }}
    }} else {{
      const n = 230;
      for (let i = 0; i < n; i++) {{
        const a = fwRng() * Math.PI * 2, sp = s0 * (0.82 + fwRng() * 0.18);
        const life = 1.4 + fwRng() * 0.7;
        const c = fwRng() < 0.25 ? [255, 255, 255] : col;
        fwParts.push({{ x: cx, y: cy, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp, life, max: life, g: U * 0.07, c }});
      }}
    }}
  }}

  function updateFw(t, dt) {{
    while (t >= fwNextT) {{
      const zone = fwRng();
      const fx = zone < 0.38 ? (0.08 + fwRng() * 0.22) : (zone < 0.76 ? (0.70 + fwRng() * 0.22) : (0.30 + fwRng() * 0.40));
      const fy = (fx > 0.30 && fx < 0.70) ? (0.07 + fwRng() * 0.13) : (0.08 + fwRng() * 0.34);
      fwBurst(fx * W, fy * H);
      fwNextT += t < tl.T_FACE_FORMED ? (0.7 + fwRng() * 1.0) : (0.9 + fwRng() * 1.0);
    }}
    const drag = Math.exp(-1.7 * dt);
    let write = 0;
    for (let i = 0; i < fwParts.length; i++) {{
      const p = fwParts[i];
      p.vx *= drag;
      p.vy = p.vy * drag + p.g * dt;
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      p.life -= dt;
      if (p.life > 0) fwParts[write++] = p;
    }}
    fwParts.length = write;
  }}

  function sstep(x) {{
    const c = x < 0 ? 0 : (x > 1 ? 1 : x);
    return c * c * c * (c * (c * 6 - 15) + 10);
  }}

  // Reusable projection buffers
  const sxArr = new Float32Array(N);
  const syArr = new Float32Array(N);
  const zArr = new Float32Array(N);
  const pxArr = new Float32Array(N);
  const pyArr = new Float32Array(N);
  const order = new Int32Array(N);
  for (let i = 0; i < N; i++) order[i] = i;

  let camYaw = 0, camPitch = 0, camZoom = 1.0;
  const rad = Math.max(1.2, (U / 720) * 1.35);

  function renderFrame(t, dt) {{
    // Fade trail layer
    trailCtx.globalCompositeOperation = "destination-out";
    trailCtx.fillStyle = "rgba(0, 0, 0, 0.28)";
    trailCtx.fillRect(0, 0, W, H);
    trailCtx.globalCompositeOperation = "lighter";

    // Camera sway + user 3D orbit
    const sway = sstep((t - tl.T_FACE_START - 1.5) / 4.0);
    const yaw = 0.17 * Math.sin(0.55 * (t - tl.T_FACE_START)) * sway + 0.05 * Math.sin(0.4 * t) + camYaw;
    const pitch = 0.04 * Math.sin(0.43 * t) * sway + camPitch;
    const cy_ = Math.cos(yaw), sy_ = Math.sin(yaw);
    const cp = Math.cos(pitch), sp = Math.sin(pitch);

    const sphereR = 0.355 * (1 + 0.012 * Math.sin(2.2 * t));
    const saAngle = 0.75 * t, tilt = 0.32;
    const ca = Math.cos(saAngle), sa = Math.sin(saAngle);
    const ct = Math.cos(tilt), st = Math.sin(tilt);
    const vcX = 0.12 * Math.sin(0.5 * t), vcY = 0.06 * Math.sin(0.37 * t) + 0.02;

    const ww = sstep((t - 7.5) / 2.5);
    const launchFade = Math.min(1, Math.max(0, t / 0.6));

    let stIdx = -1;
    for (let s = 0; s < stages.length; s++) {{
      if (t >= stages[s].tStart && t < stages[s].tEnd) {{ stIdx = s; break; }}
    }}
    if (stIdx === -1 && t >= tl.T_SPHERE_END) stIdx = stages.length - 1;
    const curSt = stIdx >= 0 ? stages[stIdx] : null;
    const prevSt = stIdx > 0 ? stages[stIdx - 1] : null;
    const stTw = curSt ? sstep((t - curSt.tStart - 0.5) / Math.max(0.001, curSt.tFormed - curSt.tStart)) : 0;
    const stMorphU = curSt ? (t - curSt.tStart) / Math.max(0.001, curSt.tFormed - curSt.tStart) : 0;
    const isMorphing = curSt && t < curSt.tFormed;
    const shimmerActive = Boolean(curSt && curSt.shimmer && t > curSt.tFormed);
    const shimmerDt = shimmerActive ? (t - curSt.tFormed) : 0;
    const shimmerY = shimmerActive ? (0.75 - (shimmerDt % 5.5) * 0.42) : 999;
    const shimmerR = shimmerActive ? ((shimmerDt % 4.5) * 0.25) : 0;
    const shimmerW = shimmerActive ? (-0.8 + (shimmerDt % 5.0) * 0.36) : 0;

    // Compute 3D position + projection per drone
    for (let i = 0; i < N; i++) {{
      const i3 = i * 3;
      let px, py, pz;

      // Helper values for vortex & sphere
      const vOm = 0.55 / (0.22 + vR[i]);
      const vA = vTh[i] + vOm * t;
      const vx = vR[i] * Math.cos(vA) + vcX;
      const vy = vY[i] + 0.04 * Math.sin(1.7 * t + phase[i]) + vcY;
      const vz = vR[i] * Math.sin(vA);

      const sx0 = sph[i3], sy0 = sph[i3 + 1], sz0 = sph[i3 + 2];
      const spX = (sx0 * ca + sz0 * sa) * sphereR;
      const spZ0 = -sx0 * sa + sz0 * ca;
      const spY = (sy0 * ct - spZ0 * st) * sphereR + 0.03;
      const spZ = (sy0 * st + spZ0 * ct) * sphereR;

      if (t < tl.T_LAUNCH) {{
        const u = t / tl.T_LAUNCH;
        const e = sstep((u - dLaunch[i] * 0.7) / 0.3);
        const arc = Math.sin(Math.PI * e);
        px = ground[i3] + (vx - ground[i3]) * e + aLaunch[i3] * arc;
        py = ground[i3 + 1] + (vy - ground[i3 + 1]) * e + aLaunch[i3 + 1] * arc;
        pz = ground[i3 + 2] + (vz - ground[i3 + 2]) * e + aLaunch[i3 + 2] * arc;
      }} else if (t < tl.T_SPHERE_START) {{
        px = vx; py = vy; pz = vz;
      }} else if (t < tl.T_SPHERE_FORMED) {{
        const u = (t - tl.T_SPHERE_START) / (tl.T_SPHERE_FORMED - tl.T_SPHERE_START);
        const e = sstep((u - dSphere[i] * 0.6) / 0.4);
        const arc = Math.sin(Math.PI * e);
        const cHalf = activeCurl * 0.5 * arc;
        const dx = spX - vx, dz = spZ - vz;
        px = vx + dx * e + aSphere[i3] * arc - dz * cHalf;
        py = vy + (spY - vy) * e + aSphere[i3 + 1] * arc;
        pz = vz + dz * e + aSphere[i3 + 2] * arc + dx * cHalf;
      }} else if (!curSt) {{
        px = spX; py = spY; pz = spZ;
      }} else if (isMorphing) {{
        const e = sstep((stMorphU - dFace[i] * 0.65) / 0.35);
        const arc = Math.sin(Math.PI * e);
        const p0x = prevSt ? prevSt.pts[i3] : spX;
        const p0y = prevSt ? prevSt.pts[i3 + 1] : spY;
        const p0z = prevSt ? prevSt.pts[i3 + 2] : spZ;
        const dx = curSt.pts[i3] - p0x, dz = curSt.pts[i3 + 2] - p0z;
        const cFull = activeCurl * arc;
        px = p0x + dx * e + aFace[i3] * arc - dz * cFull;
        py = p0y + (curSt.pts[i3 + 1] - p0y) * e + aFace[i3 + 1] * arc;
        pz = p0z + dz * e + aFace[i3 + 2] * arc + dx * cFull;
      }} else {{
        px = curSt.pts[i3] + 0.0015 * Math.sin(2 * t + phase[i]);
        py = curSt.pts[i3 + 1] + 0.0015 * Math.cos(2.3 * t + phase[i] * 2);
        pz = curSt.pts[i3 + 2];
      }}

      pxArr[i] = px;
      pyArr[i] = py;
      const rx = px * cy_ + pz * sy_;
      let rz = -px * sy_ + pz * cy_;
      const ry = py * cp - rz * sp;
      rz = py * sp + rz * cp;
      const k = tl.CAM_D / (tl.CAM_D + rz);
      sxArr[i] = W * 0.5 + rx * k * U * camZoom;
      syArr[i] = H * 0.47 - ry * k * U * camZoom;
      zArr[i] = rz;
    }}

    // Draw drones
    for (let idx = 0; idx < N; idx++) {{
      const i = order[idx];
      const sx = sxArr[i], sy = syArr[i];
      if (sx < 1 || sx >= W - 1 || sy < 1 || sy >= H - 1) continue;
      const i3 = i * 3;
      const rz = zArr[i];

      let cR, cG, cB, bri;
      if (!curSt) {{
        const scR = swarmCol[i3] / 255, scG = swarmCol[i3 + 1] / 255, scB = swarmCol[i3 + 2] / 255;
        cR = scR + (activeTheme.warm[0] - scR) * ww;
        cG = scG + (activeTheme.warm[1] - scG) * ww;
        cB = scB + (activeTheme.warm[2] - scB) * ww;
        bri = 1.0;
      }} else if (isMorphing) {{
        const pR = prevSt ? prevSt.col[i3] / 255 : activeTheme.warm[0];
        const pG = prevSt ? prevSt.col[i3 + 1] / 255 : activeTheme.warm[1];
        const pB = prevSt ? prevSt.col[i3 + 2] / 255 : activeTheme.warm[2];
        const pBri = prevSt ? prevSt.bri[i] / 255 : 1.0;
        cR = pR + (curSt.col[i3] / 255 - pR) * stTw;
        cG = pG + (curSt.col[i3 + 1] / 255 - pG) * stTw;
        cB = pB + (curSt.col[i3 + 2] / 255 - pB) * stTw;
        bri = pBri + (curSt.bri[i] / 255 - pBri) * stTw;
      }} else {{
        cR = curSt.col[i3] / 255;
        cG = curSt.col[i3 + 1] / 255;
        cB = curSt.col[i3 + 2] / 255;
        bri = curSt.bri[i] / 255;
      }}
      bri *= 0.86 + 0.14 * Math.sin(t * 6.0 + phase[i] * 3);
      const zFade = Math.min(1, Math.max(0, (rz + 0.4) / 0.8));
      bri *= 1 - 0.40 * zFade;
      if (shimmerActive) {{
        if (activeShimmer === "radial") {{
          const dr = Math.hypot(pxArr[i], pyArr[i] - 0.03) - shimmerR;
          bri *= 1 + 0.36 * Math.exp(-(dr * dr) / (0.08 * 0.08));
        }} else if (activeShimmer === "wave") {{
          const dw = (pxArr[i] + pyArr[i]) * 0.707 - shimmerW;
          bri *= 1 + 0.34 * Math.exp(-(dw * dw) / (0.09 * 0.09));
        }} else {{
          const dy = (pyArr[i] - shimmerY) / 0.09;
          bri *= 1 + 0.32 * Math.exp(-dy * dy);
        }}
      }}
      const mul = 255 * bri * launchFade;
      const r = Math.min(255, Math.max(0, (cR * mul) | 0));
      const g = Math.min(255, Math.max(0, (cG * mul) | 0));
      const b = Math.min(255, Math.max(0, (cB * mul) | 0));

      trailCtx.fillStyle = `rgb(${{r}},${{g}},${{b}})`;
      trailCtx.fillRect(sx - rad * 0.5, sy - rad * 0.5, rad, rad);
    }}

    // Fireworks
    if (dt > 0) updateFw(t, dt);
    for (let i = 0; i < fwParts.length; i++) {{
      const p = fwParts[i];
      const f = Math.pow(Math.min(1, Math.max(0, p.life / p.max)), 0.6) * (0.75 + 0.25 * Math.random());
      const r = Math.min(255, (p.c[0] * f) | 0);
      const g = Math.min(255, (p.c[1] * f) | 0);
      const b = Math.min(255, (p.c[2] * f) | 0);
      trailCtx.fillStyle = `rgb(${{r}},${{g}},${{b}})`;
      trailCtx.fillRect(p.x - rad * 0.6, p.y - rad * 0.6, rad * 1.2, rad * 1.2);
    }}

    // Composite frame
    ctx.drawImage(bgCv, 0, 0);

    // Stars
    for (let i = 0; i < starN; i++) {{
      const twS = (0.55 + 0.45 * Math.sin(t * 2.0 + starT[i])) * starB[i];
      const v = Math.min(255, twS | 0);
      ctx.fillStyle = `rgb(${{v}},${{v}},${{Math.min(255, (v * 1.1) | 0)}})`;
      ctx.fillRect(starX[i], starY[i], 1.5, 1.5);
    }}

    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    ctx.drawImage(trailCv, 0, 0);
    ctx.filter = "blur(6px)";
    ctx.globalAlpha = 0.45;
    ctx.drawImage(trailCv, 0, 0);
    ctx.restore();

    if (activeStage === "lake") {{
      const waterY = Math.floor(H * 0.85);
      const waterH = Math.min(waterY, H - waterY);
      ctx.save();
      ctx.beginPath();
      ctx.rect(0, waterY, W, waterH);
      ctx.clip();
      ctx.translate(0, waterY * 2);
      ctx.scale(1, -1);
      ctx.globalAlpha = 0.34;
      ctx.drawImage(cv, 0, waterY - waterH, W, waterH, 0, waterY - waterH, W, waterH);
      ctx.restore();
    }}
    ctx.drawImage(skyCv, 0, 0);
  }}

  // Audio & Procedural Web Audio SFX
  let audioEl = null;
  let audioCtx = null, noiseBuf = null, humGain = null, sfxOn = true;
  const btnMute = document.getElementById("btnMute");
  btnMute.style.display = "inline-block";

  function initSfx() {{
    if (AUDIO_URI || audioCtx) return;
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    audioCtx = new AC();
    const len = audioCtx.sampleRate * 0.45;
    noiseBuf = audioCtx.createBuffer(1, len, audioCtx.sampleRate);
    const ch = noiseBuf.getChannelData(0);
    for (let i = 0; i < len; i++) ch[i] = (Math.random() * 2 - 1) * Math.exp(-i / (audioCtx.sampleRate * 0.11));

    // Soft ambient drone hum
    humGain = audioCtx.createGain();
    humGain.gain.value = sfxOn && !paused ? 0.022 : 0.0;
    humGain.connect(audioCtx.destination);
    [110, 164.81].forEach((freq, idx) => {{
      const osc = audioCtx.createOscillator();
      osc.type = idx === 0 ? "sine" : "triangle";
      osc.frequency.value = freq;
      const g = audioCtx.createGain();
      g.gain.value = idx === 0 ? 0.6 : 0.3;
      osc.connect(g);
      g.connect(humGain);
      osc.start();
    }});
  }}

  function wakeAudio() {{
    if (AUDIO_URI) {{
      if (audioEl && audioEl.paused && !paused) audioEl.play().catch(() => {{}});
      return;
    }}
    initSfx();
    if (audioCtx && audioCtx.state === "suspended") audioCtx.resume().catch(() => {{}});
    if (humGain && audioCtx) humGain.gain.setTargetAtTime(sfxOn && !paused ? 0.022 : 0.0, audioCtx.currentTime, 0.15);
  }}

  function playFwSound(cx) {{
    if (AUDIO_URI || !sfxOn || paused || !audioCtx || audioCtx.state !== "running") return;
    const now = audioCtx.currentTime;
    const pan = Math.max(-0.85, Math.min(0.85, (cx / W) * 2 - 1));
    const panner = audioCtx.createStereoPanner ? audioCtx.createStereoPanner() : null;
    if (panner) {{ panner.pan.value = pan; panner.connect(audioCtx.destination); }}
    const dst = panner || audioCtx.destination;

    const osc = audioCtx.createOscillator();
    const g1 = audioCtx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(115, now);
    osc.frequency.exponentialRampToValueAtTime(36, now + 0.18);
    g1.gain.setValueAtTime(0.12, now);
    g1.gain.exponentialRampToValueAtTime(0.001, now + 0.22);
    osc.connect(g1); g1.connect(dst);
    osc.start(now); osc.stop(now + 0.23);

    if (noiseBuf) {{
      const src = audioCtx.createBufferSource();
      src.buffer = noiseBuf;
      const flt = audioCtx.createBiquadFilter();
      flt.type = "bandpass";
      flt.frequency.value = 1700 + Math.random() * 600;
      flt.Q.value = 0.8;
      const g2 = audioCtx.createGain();
      g2.gain.setValueAtTime(0.09, now + 0.02);
      g2.gain.exponentialRampToValueAtTime(0.001, now + 0.42);
      src.connect(flt); flt.connect(g2); g2.connect(dst);
      src.start(now + 0.02);
    }}
  }}

  if (AUDIO_URI) {{
    audioEl = new Audio(AUDIO_URI);
    audioEl.loop = true;
    btnMute.textContent = "Mute";
  }} else {{
    btnMute.textContent = "SFX: On";
    btnMute.classList.add("active");
  }}

  // Playback state & UI
  let t = 0, paused = false, loop = D.loop || true;
  let lastTs = performance.now();
  const btnPlay = document.getElementById("btnPlay");
  const btnRestart = document.getElementById("btnRestart");
  const btnLoop = document.getElementById("btnLoop");
  const btnShot = document.getElementById("btnShot");
  const btnCam = document.getElementById("btnCam");
  const btnFull = document.getElementById("btnFull");
  const btnPhoto = document.getElementById("btnPhoto");
  const fileInput = document.getElementById("fileInput");
  const btnHide = document.getElementById("btnHide");
  const wakeBtn = document.getElementById("wakeBtn");
  const scrub = document.getElementById("scrub");
  const timeEl = document.getElementById("time");
  const hud = document.getElementById("hud");

  function fmt(sec) {{
    const s = Math.max(0, Math.floor(sec));
    const m = Math.floor(s / 60);
    const r = s % 60;
    return `${{String(m).padStart(2, "0")}}:${{String(r).padStart(2, "0")}}`;
  }}

  function syncUi() {{
    btnPlay.textContent = paused ? "Play" : "Pause";
    btnLoop.textContent = loop ? "Loop: On" : "Loop: Off";
    btnLoop.classList.toggle("active", loop);
    scrub.value = Math.min(1000, Math.max(0, Math.round((t / totalDuration) * 1000)));
    timeEl.textContent = `${{fmt(t)}} / ${{fmt(totalDuration)}}`;
  }}

  function resetShow() {{
    t = 0;
    fwParts = [];
    fwNextT = tl.FIREWORK_START;
    trailCtx.clearRect(0, 0, W, H);
    if (audioEl) {{
      audioEl.currentTime = 0;
      if (!paused) audioEl.play().catch(() => {{}});
    }}
    syncUi();
  }}

  function togglePlay() {{
    paused = !paused;
    wakeAudio();
    if (audioEl) {{
      if (paused) audioEl.pause();
      else audioEl.play().catch(() => {{}});
    }} else if (humGain && audioCtx) {{
      humGain.gain.setTargetAtTime(sfxOn && !paused ? 0.022 : 0.0, audioCtx.currentTime, 0.1);
    }}
    syncUi();
  }}

  function seekTo(newT) {{
    t = Math.min(totalDuration, Math.max(0, newT));
    fwParts = [];
    fwNextT = Math.max(tl.FIREWORK_START, t + 0.5);
    trailCtx.clearRect(0, 0, W, H);
    if (audioEl && Number.isFinite(audioEl.duration) && audioEl.duration > 0) {{
      audioEl.currentTime = t % audioEl.duration;
    }}
    renderFrame(t, 0);
    syncUi();
  }}

  function toggleHud(force) {{
    const hide = typeof force === "boolean" ? force : !hud.classList.contains("hidden");
    hud.classList.toggle("hidden", hide);
    wakeBtn.classList.toggle("visible", hide);
  }}

  function saveShot() {{
    const a = document.createElement("a");
    a.download = `drone_show_${{Math.floor(t)}}s.png`;
    a.href = cv.toDataURL("image/png");
    a.click();
  }}

  function toggleFull() {{
    if (!document.fullscreenElement) document.documentElement.requestFullscreen().catch(() => {{}});
    else document.exitFullscreen().catch(() => {{}});
  }}

  function resetCam() {{
    camYaw = 0;
    camPitch = 0;
    camZoom = 1.0;
    if (paused) renderFrame(t, 0);
  }}

  // Client-side Studio Generators & Export (GitHub Pages / Vercel ready)
  const baseFace = stages[stages.length - 1];
  let portraitStage = {{
    pts: new Float32Array(baseFace.pts),
    col: new Uint8Array(baseFace.col),
    bri: new Uint8Array(baseFace.bri),
  }};
  let lastUploadedImg = null;
  let lastPhotoDataUrl = null;
  const STORAGE_KEY = "drone_show_settings_v2";
  const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map(v => v / 16.0);

  function bandOrderInPlace(pts, col, bri) {{
    const nb = Math.max(20, Math.floor(Math.sqrt(N) * 0.8));
    let minY = Infinity, maxY = -Infinity;
    for (let i = 0; i < N; i++) {{
      const y = pts[i * 3 + 1];
      if (y < minY) minY = y;
      if (y > maxY) maxY = y;
    }}
    const spanY = (maxY - minY) + 1e-6;
    const idx = new Int32Array(N);
    for (let i = 0; i < N; i++) idx[i] = i;
    idx.sort((a, b) => {{
      const ba = Math.floor(((maxY - pts[a * 3 + 1]) / spanY) * (nb - 1e-3));
      const bb = Math.floor(((maxY - pts[b * 3 + 1]) / spanY) * (nb - 1e-3));
      return ba !== bb ? ba - bb : pts[a * 3] - pts[b * 3];
    }});
    const oPts = new Float32Array(N * 3);
    const oCol = col ? new Uint8Array(N * 3) : null;
    const oBri = bri ? new Uint8Array(N) : null;
    for (let i = 0; i < N; i++) {{
      const s = idx[i];
      oPts[i * 3] = pts[s * 3]; oPts[i * 3 + 1] = pts[s * 3 + 1]; oPts[i * 3 + 2] = pts[s * 3 + 2];
      if (oCol) {{ oCol[i * 3] = col[s * 3]; oCol[i * 3 + 1] = col[s * 3 + 1]; oCol[i * 3 + 2] = col[s * 3 + 2]; }}
      if (oBri) oBri[i] = bri[s];
    }}
    return {{ pts: oPts, col: oCol, bri: oBri }};
  }}

  function fitCloudToN(rawPts, count) {{
    const out = new Float32Array(N * 3);
    if (count === 0) return out;
    for (let i = 0; i < N; i++) {{
      const k = i < count ? i : (i % count);
      const j = i < count ? 0 : 0.0025;
      out[i * 3] = rawPts[k * 3] + (Math.random() - 0.5) * j;
      out[i * 3 + 1] = rawPts[k * 3 + 1] + (Math.random() - 0.5) * j;
      out[i * 3 + 2] = rawPts[k * 3 + 2] + (Math.random() - 0.5) * j;
    }}
    return bandOrderInPlace(out, null, null).pts;
  }}

  function rebuildFormation(mode) {{
    const raw = new Float32Array(N * 3);
    const fRng = mulberry32(D.seed + 33);
    const gr = 0.61803398875;
    for (let i = 0; i < N; i++) {{
      const fi = i + 0.5;
      const phi = Math.acos(1 - 2 * fi / N);
      const th = Math.PI * (1 + Math.sqrt(5)) * fi;
      if (mode === "torus") {{
        const u = 2 * Math.PI * ((fi * gr) % 1.0);
        const v = 2 * Math.PI * (fi / N);
        const Rt = 0.85, rt = 0.34;
        raw[i * 3] = (Rt + rt * Math.cos(v)) * Math.cos(u);
        raw[i * 3 + 1] = rt * Math.sin(v);
        raw[i * 3 + 2] = (Rt + rt * Math.cos(v)) * Math.sin(u);
      }} else if (mode === "galaxy") {{
        const arm = i % 3;
        const radG = Math.sqrt(fi / N) * 1.15;
        const ang = radG * 3.8 + arm * (2 * Math.PI / 3) + (fRng() - 0.5) * 0.32;
        raw[i * 3] = radG * Math.cos(ang);
        raw[i * 3 + 1] = (fRng() - 0.5) * 0.16 * (1.25 - 0.7 * radG);
        raw[i * 3 + 2] = radG * Math.sin(ang);
      }} else if (mode === "starburst") {{
        const sp = 0.45 + 0.80 * Math.pow(Math.abs(Math.sin(5 * phi) * Math.cos(5 * th)), 1.5);
        raw[i * 3] = Math.sin(phi) * Math.cos(th) * sp;
        raw[i * 3 + 1] = Math.cos(phi) * sp;
        raw[i * 3 + 2] = Math.sin(phi) * Math.sin(th) * sp;
      }} else {{
        raw[i * 3] = Math.sin(phi) * Math.cos(th);
        raw[i * 3 + 1] = Math.cos(phi);
        raw[i * 3 + 2] = Math.sin(phi) * Math.sin(th);
      }}
    }}
    const nb = Math.max(20, Math.floor(Math.sqrt(N) * 0.8));
    const idx = new Int32Array(N);
    for (let i = 0; i < N; i++) idx[i] = i;
    idx.sort((a, b) => {{
      const ya = Math.max(-1, Math.min(1, raw[a * 3 + 1]));
      const yb = Math.max(-1, Math.min(1, raw[b * 3 + 1]));
      const ba = Math.floor(((1 - ya) / 2) * (nb - 1e-3));
      const bb = Math.floor(((1 - yb) / 2) * (nb - 1e-3));
      if (ba !== bb) return ba - bb;
      return Math.atan2(raw[a * 3], raw[a * 3 + 2]) - Math.atan2(raw[b * 3], raw[b * 3 + 2]);
    }});
    for (let i = 0; i < N; i++) {{
      const s = idx[i];
      sph[i * 3] = raw[s * 3]; sph[i * 3 + 1] = raw[s * 3 + 1]; sph[i * 3 + 2] = raw[s * 3 + 2];
    }}
  }}

  function rebuildMorphDelays(mode) {{
    const pts = portraitStage.pts;
    const mRng = mulberry32(D.seed + 55);
    let minY = Infinity, maxY = -Infinity, maxR = 1e-6, minD = Infinity, maxD = -Infinity;
    for (let i = 0; i < N; i++) {{
      const x = pts[i * 3], y = pts[i * 3 + 1];
      if (y < minY) minY = y;
      if (y > maxY) maxY = y;
      const r = Math.hypot(x, y - 0.03);
      if (r > maxR) maxR = r;
      const dg = x + y;
      if (dg < minD) minD = dg;
      if (dg > maxD) maxD = dg;
    }}
    const spanY = (maxY - minY) + 1e-6, spanD = (maxD - minD) + 1e-6;
    for (let i = 0; i < N; i++) {{
      const x = pts[i * 3], y = pts[i * 3 + 1];
      let base = 0;
      if (mode === "center-out") base = Math.hypot(x, y - 0.03) / maxR;
      else if (mode === "radial") base = 1.0 - Math.hypot(x, y - 0.03) / maxR;
      else if (mode === "spiral") {{
        const rn = Math.hypot(x, y - 0.03) / maxR;
        const ang = (Math.atan2(y - 0.03, x) + Math.PI) / (2 * Math.PI);
        base = (0.55 * rn + 0.45 * ang) % 1.0;
      }} else if (mode === "wave") base = ((x + y) - minD) / spanD;
      else base = (maxY - y) / spanY;
      dFace[i] = 0.74 * base + 0.26 * mRng();
    }}
  }}

  function buildTextCloud(label, height, yCenter) {{
    const cvT = document.createElement("canvas");
    cvT.width = 900; cvT.height = 240;
    const cT = cvT.getContext("2d");
    cT.fillStyle = "#000"; cT.fillRect(0, 0, 900, 240);
    cT.fillStyle = "#fff";
    cT.font = "bold 130px sans-serif";
    cT.textAlign = "center";
    cT.textBaseline = "middle";
    cT.fillText(label, 450, 120, 860);
    const data = cT.getImageData(0, 0, 900, 240).data;
    const xs = [], ys = [];
    for (let y = 0; y < 240; y += 3) {{
      for (let x = 0; x < 900; x += 3) {{
        if (data[(y * 900 + x) * 4] > 127) {{ xs.push(x - 450); ys.push(120 - y); }}
      }}
    }}
    if (xs.length === 0) return new Float32Array(N * 3);
    let maxAbsX = 1, maxAbsY = 1;
    for (let i = 0; i < xs.length; i++) {{
      if (Math.abs(xs[i]) > maxAbsX) maxAbsX = Math.abs(xs[i]);
      if (Math.abs(ys[i]) > maxAbsY) maxAbsY = Math.abs(ys[i]);
    }}
    const sc = Math.min((height * 0.5) / maxAbsY, 0.44 / maxAbsX);
    const raw = new Float32Array(xs.length * 3);
    for (let i = 0; i < xs.length; i++) {{
      raw[i * 3] = xs[i] * sc;
      raw[i * 3 + 1] = ys[i] * sc + yCenter;
      raw[i * 3 + 2] = -0.02;
    }}
    return fitCloudToN(raw, xs.length);
  }}

  function buildHeartCloud() {{
    const hRng = mulberry32(D.seed + 88);
    const raw = new Float32Array(N * 3);
    for (let i = 0; i < N; i++) {{
      const u = hRng() * Math.PI * 2;
      const r = Math.sqrt(0.78 + hRng() * 0.22);
      const x = 16 * Math.pow(Math.sin(u), 3) * r * 0.024;
      const y = (13 * Math.cos(u) - 5 * Math.cos(2 * u) - 2 * Math.cos(3 * u) - Math.cos(4 * u)) * r * 0.024 + 0.05;
      const z = (hRng() - 0.5) * 2.2 * (1 - 0.3 * r) * 0.024;
      raw[i * 3] = x; raw[i * 3 + 1] = y; raw[i * 3 + 2] = z;
    }}
    return bandOrderInPlace(raw, null, null).pts;
  }}

  function buildHelixCloud() {{
    const raw = new Float32Array(N * 3);
    const col = new Uint8Array(N * 3);
    const bri = new Uint8Array(N).fill(235);
    const nS = Math.floor(N * 0.38);
    for (let i = 0; i < N; i++) {{
      if (i < nS * 2) {{
        const k = i % nS;
        const off = i < nS ? 0 : Math.PI;
        const t1 = -2.5 * Math.PI + (5 * Math.PI * k) / Math.max(1, nS - 1);
        const y1 = -0.52 + (1.04 * k) / Math.max(1, nS - 1);
        raw[i * 3] = 0.24 * Math.cos(t1 + off);
        raw[i * 3 + 1] = y1;
        raw[i * 3 + 2] = 0.24 * Math.sin(t1 + off);
        const c = i < nS ? [64, 224, 255] : [255, 97, 204];
        col[i * 3] = c[0]; col[i * 3 + 1] = c[1]; col[i * 3 + 2] = c[2];
      }} else {{
        const b = (i - nS * 2) % 14;
        const u = ((i - nS * 2) / Math.max(1, N - nS * 2));
        const tb = -2.3 * Math.PI + 4.6 * Math.PI * (b / 13);
        const yb = -0.48 + 0.96 * (b / 13);
        const f = 0.08 + 0.84 * ((u * 14) % 1.0);
        raw[i * 3] = 0.24 * (Math.cos(tb) * (1 - f) + Math.cos(tb + Math.PI) * f);
        raw[i * 3 + 1] = yb;
        raw[i * 3 + 2] = 0.24 * (Math.sin(tb) * (1 - f) + Math.sin(tb + Math.PI) * f);
        col[i * 3] = 255; col[i * 3 + 1] = 235; col[i * 3 + 2] = 166;
      }}
    }}
    return bandOrderInPlace(raw, col, bri);
  }}

  function solidColor(rgb01, bVal) {{
    const col = new Uint8Array(N * 3);
    const bri = new Uint8Array(N).fill(bVal);
    const r = Math.min(255, (rgb01[0] * 255) | 0);
    const g = Math.min(255, (rgb01[1] * 255) | 0);
    const b = Math.min(255, (rgb01[2] * 255) | 0);
    for (let i = 0; i < N; i++) {{ col[i * 3] = r; col[i * 3 + 1] = g; col[i * 3 + 2] = b; }}
    return {{ col, bri }};
  }}

  function rebuildStages() {{
    const next = [];
    let curT = tl.T_SPHERE_END;
    if (activeIntro === "heart") {{
      const hp = buildHeartCloud();
      const hc = new Uint8Array(N * 3);
      for (let i = 0; i < N; i++) {{
        const f = Math.min(1, Math.max(0, (hp[i * 3 + 1] + 0.45) / 0.9));
        hc[i * 3] = 255; hc[i * 3 + 1] = (51 + f * 133) | 0; hc[i * 3 + 2] = (115 + f * 94) | 0;
      }}
      next.push({{ pts: hp, col: hc, bri: new Uint8Array(N).fill(235), tStart: curT, tFormed: curT + 2.4, tEnd: curT + 5.0, shimmer: false }});
      curT += 5.0;
    }} else if (activeIntro === "helix") {{
      const hx = buildHelixCloud();
      next.push({{ pts: hx.pts, col: hx.col, bri: hx.bri, tStart: curT, tFormed: curT + 2.4, tEnd: curT + 5.0, shimmer: false }});
      curT += 5.0;
    }} else if (activeIntro === "countdown") {{
      for (const [lbl, tint] of [["3", [1, 0.85, 0.35]], ["2", [0.4, 0.9, 1]], ["1", [1, 0.45, 0.78]]]) {{
        const sc = solidColor(tint, 245);
        next.push({{ pts: buildTextCloud(lbl, 0.58, 0.05), col: sc.col, bri: sc.bri, tStart: curT, tFormed: curT + 1.2, tEnd: curT + 2.0, shimmer: false }});
        curT += 2.0;
      }}
    }}
    const morphDt = tl.T_FACE_FORMED - tl.T_FACE_START;
    const pFormed = curT + morphDt;
    const fin = activeFinale.trim();
    const pEnd = fin ? (pFormed + (D.hold || 6.5)) : 1e9;
    next.push({{ pts: portraitStage.pts, col: portraitStage.col, bri: portraitStage.bri, tStart: curT, tFormed: pFormed, tEnd: pEnd, shimmer: true }});
    if (fin) {{
      const fc = solidColor(activeTheme.warm, 245);
      const fFormed = pEnd + 3.2;
      next.push({{ pts: buildTextCloud(fin, 0.34, 0.04), col: fc.col, bri: fc.bri, tStart: pEnd, tFormed: fFormed, tEnd: 1e9, shimmer: true }});
      totalDuration = Math.max(28.0, fFormed + 6.0);
    }} else {{
      totalDuration = Math.max(28.0, pFormed + 6.0);
    }}
    stages.length = 0;
    for (const s of next) stages.push(s);
    syncUi();
    if (paused) renderFrame(t, 0);
  }}

  function processPhotoImage(img) {{
    lastUploadedImg = img;
    const maxD = 420;
    const sc0 = Math.min(1, maxD / Math.max(img.width, img.height));
    const iw0 = Math.max(32, Math.round(img.width * sc0));
    const ih0 = Math.max(32, Math.round(img.height * sc0));
    const tmp = document.createElement("canvas");
    tmp.width = iw0; tmp.height = ih0;
    const tctx = tmp.getContext("2d");
    tctx.drawImage(img, 0, 0, iw0, ih0);
    try {{
      lastPhotoDataUrl = tmp.toDataURL("image/png");
      idbSet("photoDataUrl", lastPhotoDataUrl);
    }} catch (_) {{ lastPhotoDataUrl = null; }}
    const px0 = tctx.getImageData(0, 0, iw0, ih0).data;

    // 1) Foreground mask: check alpha first, else border flood-fill BFS
    let fg0 = new Uint8Array(iw0 * ih0);
    let alphaFgCount = 0;
    for (let i = 0; i < iw0 * ih0; i++) {{
      if (px0[i * 4 + 3] > 127) {{ fg0[i] = 1; alphaFgCount++; }}
    }}
    const alphaFrac = alphaFgCount / (iw0 * ih0);
    let hasMask = alphaFrac > 0.05 && alphaFrac < 0.96;

    if (!hasMask && activeBg !== "keep") {{
      // Smooth 3x3 copy for noise-free gradient flood-fill (matching Python background_mask)
      const sm = new Uint8Array(iw0 * ih0 * 3);
      for (let y = 0; y < ih0; y++) {{
        for (let x = 0; x < iw0; x++) {{
          let sr = 0, sg = 0, sb = 0, cnt = 0;
          for (let dy = -1; dy <= 1; dy++) {{
            const yy = y + dy;
            if (yy < 0 || yy >= ih0) continue;
            for (let dx = -1; dx <= 1; dx++) {{
              const xx = x + dx;
              if (xx < 0 || xx >= iw0) continue;
              const p4 = (yy * iw0 + xx) * 4;
              sr += px0[p4]; sg += px0[p4 + 1]; sb += px0[p4 + 2]; cnt++;
            }}
          }}
          const d3 = (y * iw0 + x) * 3;
          sm[d3] = (sr / cnt) | 0; sm[d3 + 1] = (sg / cnt) | 0; sm[d3 + 2] = (sb / cnt) | 0;
        }}
      }}
      const bg = new Uint8Array(iw0 * ih0);
      // Adaptive threshold: tight (24) on uniform studio backdrops, 44 on textured backgrounds
      let bSum = 0, bSq = 0, bCnt = 0;
      for (let x = 0; x < iw0; x++) {{
        for (const y of [0, ih0 - 1]) {{
          const s3 = (y * iw0 + x) * 3;
          const lumB = 0.299 * sm[s3] + 0.587 * sm[s3 + 1] + 0.114 * sm[s3 + 2];
          bSum += lumB; bSq += lumB * lumB; bCnt++;
        }}
      }}
      for (let y = 0; y < ih0; y++) {{
        for (const x of [0, iw0 - 1]) {{
          const s3 = (y * iw0 + x) * 3;
          const lumB = 0.299 * sm[s3] + 0.587 * sm[s3 + 1] + 0.114 * sm[s3 + 2];
          bSum += lumB; bSq += lumB * lumB; bCnt++;
        }}
      }}
      const bMean = bSum / Math.max(1, bCnt);
      const bStd = Math.sqrt(Math.max(0, bSq / Math.max(1, bCnt) - bMean * bMean));
      const floodThresh = bStd < 18 ? 24 : 44;
      const q = new Int32Array(iw0 * ih0);
      const qSr = new Uint8Array(iw0 * ih0);
      const qSg = new Uint8Array(iw0 * ih0);
      const qSb = new Uint8Array(iw0 * ih0);
      let head = 0, tail = 0;
      const seeds = [];
      for (let k = 0; k <= 8; k++) {{
        const f = k / 8;
        const sx_ = Math.min(iw0 - 1, Math.floor(f * (iw0 - 1)));
        const sy_ = Math.min(ih0 - 1, Math.floor(f * (ih0 - 1)));
        seeds.push(sx_, (ih0 - 1) * iw0 + sx_, sy_ * iw0, sy_ * iw0 + (iw0 - 1));
      }}
      for (const sd of seeds) {{
        if (bg[sd]) continue;
        const sr = sm[sd * 3], sg = sm[sd * 3 + 1], sb = sm[sd * 3 + 2];
        bg[sd] = 1;
        q[tail] = sd; qSr[tail] = sr; qSg[tail] = sg; qSb[tail] = sb; tail++;
        while (head < tail) {{
          const cur = q[head];
          const r0 = qSr[head], g0 = qSg[head], b0 = qSb[head];
          head++;
          const cr = sm[cur * 3], cg = sm[cur * 3 + 1], cb = sm[cur * 3 + 2];
          const cx = cur % iw0, cy = (cur / iw0) | 0;
          const nbrs = [];
          if (cx > 0) nbrs.push(cur - 1);
          if (cx < iw0 - 1) nbrs.push(cur + 1);
          if (cy > 0) nbrs.push(cur - iw0);
          if (cy < ih0 - 1) nbrs.push(cur + iw0);
          for (const nb of nbrs) {{
            if (bg[nb]) continue;
            const n3 = nb * 3;
            const nr = sm[n3], ng = sm[n3 + 1], nb_ = sm[n3 + 2];
            if (Math.abs(nr - r0) + Math.abs(ng - g0) + Math.abs(nb_ - b0) <= floodThresh) {{
              bg[nb] = 1;
              q[tail] = nb; qSr[tail] = r0; qSg[tail] = g0; qSb[tail] = b0; tail++;
            }}
          }}
        }}
      }}
      // Close small interior holes (1-pass 3x3 dilation then erosion)
      const fgTmp = new Uint8Array(iw0 * ih0);
      for (let y = 0; y < ih0; y++) {{
        for (let x = 0; x < iw0; x++) {{
          let anyFg = 0;
          for (let dy = -1; dy <= 1 && !anyFg; dy++) {{
            const yy = y + dy; if (yy < 0 || yy >= ih0) continue;
            for (let dx = -1; dx <= 1; dx++) {{
              const xx = x + dx; if (xx >= 0 && xx < iw0 && !bg[yy * iw0 + xx]) {{ anyFg = 1; break; }}
            }}
          }}
          fgTmp[y * iw0 + x] = anyFg;
        }}
      }}
      let fgCount = 0;
      for (let y = 0; y < ih0; y++) {{
        for (let x = 0; x < iw0; x++) {{
          let allFg = 1;
          for (let dy = -1; dy <= 1 && allFg; dy++) {{
            const yy = y + dy; if (yy < 0 || yy >= ih0) continue;
            for (let dx = -1; dx <= 1; dx++) {{
              const xx = x + dx; if (xx >= 0 && xx < iw0 && !fgTmp[yy * iw0 + xx]) {{ allFg = 0; break; }}
            }}
          }}
          fg0[y * iw0 + x] = allFg;
          if (allFg) fgCount++;
        }}
      }}
      const frac = fgCount / (iw0 * ih0);
      hasMask = frac >= 0.06 && frac <= 0.96;
    }}

    // 2) Crop to subject bounding box (with 3% padding) if mask is valid
    let x0 = 0, y0 = 0, x1 = iw0, y1 = ih0;
    if (hasMask) {{
      let minX = iw0, minY = ih0, maxX = 0, maxY = 0;
      for (let y = 0; y < ih0; y++) {{
        for (let x = 0; x < iw0; x++) {{
          if (fg0[y * iw0 + x]) {{
            if (x < minX) minX = x;
            if (x > maxX) maxX = x;
            if (y < minY) minY = y;
            if (y > maxY) maxY = y;
          }}
        }}
      }}
      if (maxX > minX && maxY > minY) {{
        const pad = Math.floor(0.03 * Math.max(iw0, ih0));
        x0 = Math.max(0, minX - pad);
        y0 = Math.max(0, minY - pad);
        x1 = Math.min(iw0, maxX + 1 + pad);
        y1 = Math.min(ih0, maxY + 1 + pad);
      }}
    }}

    const iw = Math.max(16, x1 - x0);
    const ih = Math.max(16, y1 - y0);
    const lum = new Float32Array(iw * ih);
    const mask = new Uint8Array(iw * ih);
    const rgbCrop = new Uint8Array(iw * ih * 3);
    const vals = [];
    for (let y = 0; y < ih; y++) {{
      const ny = (y - ih / 2) / (ih / 2);
      for (let x = 0; x < iw; x++) {{
        const nx = (x - iw / 2) / (iw / 2);
        const srcIdx = (y + y0) * iw0 + (x + x0);
        const dstIdx = y * iw + x;
        const s4 = srcIdx * 4, d3 = dstIdx * 3;
        rgbCrop[d3] = px0[s4]; rgbCrop[d3 + 1] = px0[s4 + 1]; rgbCrop[d3 + 2] = px0[s4 + 2];
        const l = (0.299 * px0[s4] + 0.587 * px0[s4 + 1] + 0.114 * px0[s4 + 2]) / 255;
        lum[dstIdx] = l;
        const inFg = hasMask ? fg0[srcIdx] : (nx * nx + ny * ny <= 1.0 ? 1 : 0);
        if (inFg) {{
          mask[dstIdx] = 1;
          vals.push(l);
        }}
      }}
    }}
    if (vals.length < 20) return;
    vals.sort((a, b) => a - b);
    const lo = vals[Math.floor(vals.length * 0.02)];
    const hi = vals[Math.floor(vals.length * 0.98)];
    const span = Math.max(hi - lo, 0.001);
    const tone0 = new Float32Array(iw * ih);
    for (let i = 0; i < iw * ih; i++) {{
      let tv = Math.min(1, Math.max(0, (lum[i] - lo) / span));
      if (activeInvert) tv = 1 - tv;
      tone0[i] = tv;
    }}

    // 3) Local unsharp contrast so facial features / outlines pop
    const radB = Math.max(2, Math.round(Math.max(iw, ih) / 45));
    const blurH = new Float32Array(iw * ih);
    const blurV = new Float32Array(iw * ih);
    for (let y = 0; y < ih; y++) {{
      for (let x = 0; x < iw; x++) {{
        let sum = 0, cnt = 0;
        const xa = Math.max(0, x - radB), xb = Math.min(iw - 1, x + radB);
        for (let k = xa; k <= xb; k++) {{ sum += tone0[y * iw + k]; cnt++; }}
        blurH[y * iw + x] = sum / cnt;
      }}
    }}
    for (let y = 0; y < ih; y++) {{
      for (let x = 0; x < iw; x++) {{
        let sum = 0, cnt = 0;
        const ya = Math.max(0, y - radB), yb = Math.min(ih - 1, y + radB);
        for (let k = ya; k <= yb; k++) {{ sum += blurH[k * iw + x]; cnt++; }}
        blurV[y * iw + x] = sum / cnt;
      }}
    }}
    const tone = new Float32Array(iw * ih);
    const tVals = [];
    for (let i = 0; i < iw * ih; i++) {{
      const tv = Math.min(1, Math.max(0, tone0[i] + 1.1 * (tone0[i] - blurV[i])));
      tone[i] = tv;
      if (mask[i]) tVals.push(tv);
    }}
    tVals.sort((a, b) => a - b);
    const thr = tVals[Math.floor(tVals.length * (activeDarkCut / 100))];

    function sampleHex(s, collect) {{
      const dy = s * 0.8660254;
      const nj = Math.floor(ih / dy) + 1, ni = Math.floor(iw / s) + 2;
      const xs = [], ys = [], tvs = [], cols = [];
      let count = 0;
      for (let j = 0; j < nj; j++) {{
        const py_ = j * dy;
        if (py_ >= ih - 1) continue;
        const yi = py_ | 0;
        for (let i = 0; i < ni; i++) {{
          const px_ = i * s + (j % 2) * s * 0.5;
          if (px_ >= iw - 1) continue;
          const xi = px_ | 0;
          const idx = yi * iw + xi;
          if (!mask[idx]) continue;
          const tv = tone[idx];
          if (tv + (BAYER[(j % 4) * 4 + (i % 4)] - 0.5) * 0.35 > thr) {{
            count++;
            if (collect) {{
              xs.push(px_); ys.push(py_); tvs.push(tv);
              const d3 = idx * 3;
              cols.push(rgbCrop[d3], rgbCrop[d3 + 1], rgbCrop[d3 + 2]);
            }}
          }}
        }}
      }}
      return collect ? {{ count, xs, ys, tvs, cols }} : count;
    }}

    let loS = 1.0, hiS = Math.max(iw, ih);
    for (let it = 0; it < 24; it++) {{
      const mid = (loS + hiS) * 0.5;
      if (sampleHex(mid, false) > N) loS = mid;
      else hiS = mid;
    }}
    const res = sampleHex(hiS, true);
    if (res.count === 0) return;

    const sc = Math.min(1.18 / ih, 0.90 / iw);
    let minPX = Infinity, maxPX = -Infinity, minPY = Infinity, maxPY = -Infinity;
    const xTmp = new Float32Array(res.count);
    const yTmp = new Float32Array(res.count);
    for (let i = 0; i < res.count; i++) {{
      const pxv = (res.xs[i] - iw / 2) * sc;
      const pyv = -(res.ys[i] - ih / 2) * sc;
      xTmp[i] = pxv; yTmp[i] = pyv;
      if (pxv < minPX) minPX = pxv;
      if (pxv > maxPX) maxPX = pxv;
      if (pyv < minPY) minPY = pyv;
      if (pyv > maxPY) maxPY = pyv;
    }}
    const offX = (maxPX + minPX) * 0.5;
    const offY = (maxPY + minPY) * 0.5 - 0.03;
    const maxAbsX = Math.max(0.001, Math.abs(maxPX - offX), Math.abs(minPX - offX));
    const maxAbsY = Math.max(0.001, Math.abs(maxPY - offY), Math.abs(minPY - offY));

    const rawPts = new Float32Array(N * 3);
    const rawCol = new Uint8Array(N * 3);
    const rawBri = new Uint8Array(N);
    const w0 = activeTheme.warm[0], w1 = activeTheme.warm[1], w2 = activeTheme.warm[2];
    for (let i = 0; i < N; i++) {{
      const k = i < res.count ? i : (i % res.count);
      const x = xTmp[k] - offX;
      const y = yTmp[k] - offY;
      const tv = res.tvs[k];
      const rx = x / maxAbsX, ry = y / maxAbsY;
      const z = -(0.11 * Math.sqrt(Math.max(0, 1 - 0.55 * rx * rx - 0.35 * ry * ry)) + 0.035 * tv);
      rawPts[i * 3] = x; rawPts[i * 3 + 1] = y; rawPts[i * 3 + 2] = z;
      if (activeColor === "photo") {{
        const r0 = res.cols[k * 3] / 255, g0 = res.cols[k * 3 + 1] / 255, b0 = res.cols[k * 3 + 2] / 255;
        const mx = Math.max(r0, g0, b0, 0.35);
        rawCol[i * 3] = Math.min(255, ((0.65 * (r0 / mx) + 0.35 * w0) * 255) | 0);
        rawCol[i * 3 + 1] = Math.min(255, ((0.65 * (g0 / mx) + 0.35 * w1) * 255) | 0);
        rawCol[i * 3 + 2] = Math.min(255, ((0.65 * (b0 / mx) + 0.35 * w2) * 255) | 0);
      }} else if (activeColor === "white") {{
        rawCol[i * 3] = 255; rawCol[i * 3 + 1] = 247; rawCol[i * 3 + 2] = 235;
      }} else {{
        rawCol[i * 3] = Math.min(255, (w0 * 255) | 0);
        rawCol[i * 3 + 1] = Math.min(255, (w1 * 255) | 0);
        rawCol[i * 3 + 2] = Math.min(255, (w2 * 255) | 0);
      }}
      rawBri[i] = Math.min(255, ((0.45 + 0.55 * tv) * 255) | 0);
    }}
    portraitStage = bandOrderInPlace(rawPts, rawCol, rawBri);
    rebuildMorphDelays(activeMorph);
    rebuildStages();
    saveSettings();
  }}

  function loadBrowserPhoto(file) {{
    if (!file || !file.type.startsWith("image/")) return;
    const img = new Image();
    const url = URL.createObjectURL(file);
    img.onload = () => {{ URL.revokeObjectURL(url); processPhotoImage(img); }};
    img.src = url;
  }}

  // Drawer & Controls wiring
  const drawer = document.getElementById("drawer");
  const btnSettings = document.getElementById("btnSettings");
  const btnCloseDrawer = document.getElementById("btnCloseDrawer");
  const btnPhoto2 = document.getElementById("btnPhoto2");
  const btnMusic = document.getElementById("btnMusic");
  const btnClearMusic = document.getElementById("btnClearMusic");
  const musicInput = document.getElementById("musicInput");
  const dTheme = document.getElementById("dTheme");
  const dFormation = document.getElementById("dFormation");
  const dMorph = document.getElementById("dMorph");
  const dShimmer = document.getElementById("dShimmer");
  const dStage = document.getElementById("dStage");
  const dIntro = document.getElementById("dIntro");
  const dColor = document.getElementById("dColor");
  const dBg = document.getElementById("dBg");
  const dCurl = document.getElementById("dCurl");
  const lblCurl = document.getElementById("lblCurl");
  const dCut = document.getElementById("dCut");
  const lblCut = document.getElementById("lblCut");
  const dInvert = document.getElementById("dInvert");
  const dFinale = document.getElementById("dFinale");
  const btnRecVideo = document.getElementById("btnRecVideo");
  const btnExportHtml = document.getElementById("btnExportHtml");
  const btnResetDefaults = document.getElementById("btnResetDefaults");
  const exportStatus = document.getElementById("exportStatus");

  function syncDrawerInputs() {{
    dTheme.value = activeThemeName;
    dFormation.value = activeFormation;
    dMorph.value = activeMorph;
    dShimmer.value = activeShimmer;
    dStage.value = activeStage;
    dIntro.value = activeIntro;
    dColor.value = activeColor;
    dBg.value = activeBg;
    dCurl.value = Math.round(activeCurl * 100);
    lblCurl.textContent = activeCurl.toFixed(2);
    dCut.value = Math.round(activeDarkCut);
    lblCut.textContent = Math.round(activeDarkCut);
    dInvert.checked = activeInvert;
    dFinale.value = activeFinale;
  }}

  // IndexedDB persistence for large photo & music assets
  function openIdb() {{
    return new Promise((resolve, reject) => {{
      if (!window.indexedDB) return reject(new Error("no idb"));
      const req = indexedDB.open("drone_show_db", 1);
      req.onupgradeneeded = () => {{
        const db = req.result;
        if (!db.objectStoreNames.contains("assets")) db.createObjectStore("assets");
      }};
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    }});
  }}
  function idbSet(key, val) {{
    openIdb().then(db => {{
      const tx = db.transaction("assets", "readwrite");
      tx.objectStore("assets").put(val, key);
    }}).catch(() => {{}});
  }}
  function idbGet(key) {{
    return openIdb().then(db => new Promise((resolve) => {{
      const tx = db.transaction("assets", "readonly");
      const req = tx.objectStore("assets").get(key);
      req.onsuccess = () => resolve(req.result || null);
      req.onerror = () => resolve(null);
    }})).catch(() => null);
  }}
  function idbClear() {{
    openIdb().then(db => {{
      const tx = db.transaction("assets", "readwrite");
      tx.objectStore("assets").clear();
    }}).catch(() => {{}});
  }}

  function saveSettings() {{
    try {{
      const payload = {{
        themeName: activeThemeName,
        formation: activeFormation,
        morph: activeMorph,
        shimmer: activeShimmer,
        stage: activeStage,
        intro: activeIntro,
        color: activeColor,
        bg: activeBg,
        curl: activeCurl,
        darkCut: activeDarkCut,
        invert: activeInvert,
        finale: activeFinale,
        loop,
      }};
      localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
    }} catch (_) {{}}
  }}

  function applyAudioUri(uri) {{
    if (!uri) return;
    customAudioUri = uri;
    if (audioEl) audioEl.pause();
    audioEl = new Audio(customAudioUri);
    audioEl.loop = true;
    if (humGain && audioCtx) humGain.gain.setTargetAtTime(0.0, audioCtx.currentTime, 0.05);
    btnMute.textContent = "Mute";
    btnMute.classList.remove("active");
    btnClearMusic.style.display = "inline-block";
  }}

  function loadSettings() {{
    if (D.studioMode === false) return;
    try {{
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {{
        const s = JSON.parse(raw);
        if (s.themeName && D.themes && D.themes[s.themeName]) {{
          activeThemeName = s.themeName;
          activeTheme = D.themes[activeThemeName];
          FW_PAL = activeTheme.fw;
          rebuildBg();
        }}
        if (s.formation) {{ activeFormation = s.formation; rebuildFormation(activeFormation); }}
        if (s.shimmer) activeShimmer = s.shimmer;
        if (s.stage) {{ activeStage = s.stage; rebuildStage(activeStage); }}
        if (s.intro) activeIntro = s.intro;
        if (s.color) activeColor = s.color;
        if (s.bg) activeBg = s.bg;
        if (typeof s.curl === "number") activeCurl = s.curl;
        if (typeof s.darkCut === "number") activeDarkCut = s.darkCut;
        if (typeof s.invert === "boolean") activeInvert = s.invert;
        if (typeof s.finale === "string") activeFinale = s.finale;
        if (typeof s.loop === "boolean") loop = s.loop;
        if (s.morph) {{ activeMorph = s.morph; rebuildMorphDelays(activeMorph); }}
        syncDrawerInputs();
        rebuildStages();
      }}
    }} catch (_) {{}}
    idbGet("photoDataUrl").then(pUrl => {{
      if (pUrl) {{
        const img = new Image();
        img.onload = () => processPhotoImage(img);
        img.src = pUrl;
      }}
    }});
    idbGet("musicDataUrl").then(mUrl => {{
      if (mUrl) applyAudioUri(mUrl);
    }});
  }}

  function resetToDefaults() {{
    try {{ localStorage.removeItem(STORAGE_KEY); }} catch (_) {{}}
    idbClear();
    activeThemeName = D.themeName || "classic";
    activeTheme = (D.themes && D.themes[activeThemeName]) || D.theme;
    FW_PAL = activeTheme.fw;
    activeFormation = D.formation || "sphere";
    activeMorph = D.morph || "top-down";
    activeShimmer = D.shimmerMode || "down";
    activeStage = D.stage || "city";
    activeIntro = D.intro || "none";
    activeColor = D.colorMode || "warm";
    activeBg = D.bgMode || "auto";
    activeCurl = D.curl != null ? D.curl : 0.35;
    activeDarkCut = D.darkCut != null ? D.darkCut : 16;
    activeInvert = Boolean(D.invert);
    activeFinale = D.finale || "";
    loop = D.loop || true;
    lastUploadedImg = null;
    lastPhotoDataUrl = null;
    portraitStage = {{
      pts: new Float32Array(baseFace.pts),
      col: new Uint8Array(baseFace.col),
      bri: new Uint8Array(baseFace.bri),
    }};
    if (audioEl) {{ audioEl.pause(); audioEl = null; }}
    customAudioUri = AUDIO_URI;
    if (AUDIO_URI) {{
      audioEl = new Audio(AUDIO_URI);
      audioEl.loop = true;
      btnMute.textContent = "Mute";
    }} else {{
      btnMute.textContent = sfxOn ? "SFX: On" : "SFX: Off";
      btnMute.classList.toggle("active", sfxOn);
    }}
    btnClearMusic.style.display = "none";
    rebuildBg();
    rebuildStage(activeStage);
    rebuildFormation(activeFormation);
    rebuildMorphDelays(activeMorph);
    rebuildStages();
    syncDrawerInputs();
    resetCam();
    exportStatus.style.display = "block";
    exportStatus.textContent = "Reset all settings to default.";
  }}

  for (const name of Object.keys(D.themes || {{}})) {{
    const opt = document.createElement("option");
    opt.value = name;
    opt.textContent = name[0].toUpperCase() + name.slice(1);
    dTheme.appendChild(opt);
  }}
  dTheme.value = activeThemeName;
  dFormation.value = activeFormation;
  dMorph.value = activeMorph;
  dShimmer.value = activeShimmer;
  dStage.value = activeStage;
  dIntro.value = activeIntro;
  dColor.value = activeColor;
  dCurl.value = Math.round(activeCurl * 100);
  lblCurl.textContent = activeCurl.toFixed(2);
  dCut.value = Math.round(activeDarkCut);
  lblCut.textContent = Math.round(activeDarkCut);
  dInvert.checked = activeInvert;
  dFinale.value = activeFinale;

  function toggleDrawer(force) {{
    const hide = typeof force === "boolean" ? force : !drawer.classList.contains("hidden");
    drawer.classList.toggle("hidden", hide);
    btnSettings.classList.toggle("active", !hide);
  }}
  btnSettings.onclick = () => toggleDrawer();
  btnCloseDrawer.onclick = () => toggleDrawer(true);

  btnPhoto.onclick = () => fileInput.click();
  btnPhoto2.onclick = () => fileInput.click();
  fileInput.onchange = (e) => {{
    if (e.target.files && e.target.files[0]) loadBrowserPhoto(e.target.files[0]);
    fileInput.value = "";
  }};
  cv.addEventListener("dragover", (e) => e.preventDefault());
  cv.addEventListener("drop", (e) => {{
    e.preventDefault();
    if (D.studioMode !== false && e.dataTransfer.files && e.dataTransfer.files[0]) loadBrowserPhoto(e.dataTransfer.files[0]);
  }});

  // Music upload
  btnMusic.onclick = () => musicInput.click();
  musicInput.onchange = (e) => {{
    const file = e.target.files && e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {{
      applyAudioUri(reader.result);
      idbSet("musicDataUrl", reader.result);
      if (!paused) audioEl.play().catch(() => {{}});
    }};
    reader.readAsDataURL(file);
    musicInput.value = "";
  }};
  btnClearMusic.onclick = () => {{
    if (audioEl) {{ audioEl.pause(); audioEl = null; }}
    customAudioUri = null;
    idbSet("musicDataUrl", null);
    btnClearMusic.style.display = "none";
    btnMute.textContent = sfxOn ? "SFX: On" : "SFX: Off";
    btnMute.classList.toggle("active", sfxOn);
  }};

  dTheme.onchange = () => {{
    if (D.themes && D.themes[dTheme.value]) {{
      activeThemeName = dTheme.value;
      activeTheme = D.themes[activeThemeName];
      FW_PAL = activeTheme.fw;
      rebuildBg();
      if (lastUploadedImg) processPhotoImage(lastUploadedImg);
      else {{ saveSettings(); if (paused) renderFrame(t, 0); }}
    }}
  }};
  dFormation.onchange = () => {{
    activeFormation = dFormation.value;
    rebuildFormation(activeFormation);
    saveSettings();
    if (paused) renderFrame(t, 0);
  }};
  dMorph.onchange = () => {{
    activeMorph = dMorph.value;
    rebuildMorphDelays(activeMorph);
    saveSettings();
    if (paused) renderFrame(t, 0);
  }};
  dShimmer.onchange = () => {{
    activeShimmer = dShimmer.value;
    saveSettings();
    if (paused) renderFrame(t, 0);
  }};
  dStage.onchange = () => {{
    activeStage = dStage.value;
    rebuildStage(activeStage);
    saveSettings();
    if (paused) renderFrame(t, 0);
  }};
  dIntro.onchange = () => {{
    activeIntro = dIntro.value;
    rebuildStages();
    saveSettings();
  }};
  dColor.onchange = () => {{
    activeColor = dColor.value;
    if (lastUploadedImg) processPhotoImage(lastUploadedImg);
    else {{
      const w0 = activeTheme.warm;
      for (let i = 0; i < N; i++) {{
        if (activeColor === "white") {{
          portraitStage.col[i * 3] = 255; portraitStage.col[i * 3 + 1] = 247; portraitStage.col[i * 3 + 2] = 235;
        }} else if (activeColor === "warm") {{
          portraitStage.col[i * 3] = (w0[0] * 255) | 0; portraitStage.col[i * 3 + 1] = (w0[1] * 255) | 0; portraitStage.col[i * 3 + 2] = (w0[2] * 255) | 0;
        }} else {{
          portraitStage.col[i * 3] = baseFace.col[i * 3]; portraitStage.col[i * 3 + 1] = baseFace.col[i * 3 + 1]; portraitStage.col[i * 3 + 2] = baseFace.col[i * 3 + 2];
        }}
      }}
      rebuildStages();
      saveSettings();
    }}
  }};
  dBg.onchange = () => {{
    activeBg = dBg.value;
    if (lastUploadedImg) processPhotoImage(lastUploadedImg);
    else saveSettings();
  }};
  dCurl.oninput = () => {{
    activeCurl = dCurl.value / 100;
    lblCurl.textContent = activeCurl.toFixed(2);
    saveSettings();
    if (paused) renderFrame(t, 0);
  }};
  dCut.oninput = () => {{
    activeDarkCut = Number(dCut.value);
    lblCut.textContent = dCut.value;
    if (lastUploadedImg) processPhotoImage(lastUploadedImg);
    else saveSettings();
  }};
  dInvert.onchange = () => {{
    activeInvert = dInvert.checked;
    if (lastUploadedImg) processPhotoImage(lastUploadedImg);
    else saveSettings();
  }};
  dFinale.onchange = () => {{
    activeFinale = dFinale.value;
    rebuildStages();
    saveSettings();
  }};
  btnResetDefaults.onclick = resetToDefaults;

  // Client-side Video Recording (MediaRecorder)
  let recActive = false, recorder = null;
  btnRecVideo.onclick = () => {{
    if (recActive) {{
      if (recorder && recorder.state === "recording") recorder.stop();
      return;
    }}
    if (typeof cv.captureStream !== "function" || typeof MediaRecorder === "undefined") {{
      exportStatus.style.display = "block";
      exportStatus.textContent = "Video recording is not supported in this browser.";
      return;
    }}
    const mimes = ["video/mp4", "video/webm;codecs=vp9", "video/webm;codecs=vp8", "video/webm"];
    const mime = mimes.find(m => MediaRecorder.isTypeSupported(m)) || "";
    const stream = cv.captureStream(30);
    const chunks = [];
    try {{
      recorder = mime ? new MediaRecorder(stream, {{ mimeType: mime, videoBitsPerSecond: 6000000 }}) : new MediaRecorder(stream);
    }} catch (err) {{
      exportStatus.style.display = "block";
      exportStatus.textContent = "Recorder error: " + err.message;
      return;
    }}
    recActive = true;
    btnRecVideo.textContent = "Stop Recording";
    exportStatus.style.display = "block";
    exportStatus.textContent = "Recording full show from 00:00...";
    const prevLoop = loop;
    loop = false;
    paused = false;
    resetShow();

    recorder.ondataavailable = (ev) => {{ if (ev.data && ev.data.size > 0) chunks.push(ev.data); }};
    recorder.onstop = () => {{
      recActive = false;
      loop = prevLoop;
      btnRecVideo.textContent = "Export Video";
      const ext = mime.includes("mp4") ? "mp4" : "webm";
      const blob = new Blob(chunks, {{ type: mime || "video/webm" }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `drone_show.${{ext}}`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 5000);
      exportStatus.textContent = `Downloaded drone_show.${{ext}}`;
      syncUi();
    }};
    recorder.start(250);
  }};

  // Client-side Standalone HTML Export
  function u8ToB64(u8) {{
    let bin = "";
    const chunk = 0x8000;
    for (let i = 0; i < u8.length; i += chunk) {{
      bin += String.fromCharCode.apply(null, u8.subarray(i, i + chunk));
    }}
    return btoa(bin);
  }}
  btnExportHtml.onclick = () => {{
    const outD = {{
      ...D,
      studioMode: false,
      duration: totalDuration,
      theme: activeTheme,
      themeName: activeThemeName,
      shimmerMode: activeShimmer,
      stage: activeStage,
      formation: activeFormation,
      morph: activeMorph,
      intro: activeIntro,
      colorMode: activeColor,
      darkCut: activeDarkCut,
      invert: activeInvert,
      curl: activeCurl,
      finale: activeFinale,
      sph: u8ToB64(new Uint8Array(sph.buffer)),
      delayFace: u8ToB64(new Uint8Array(dFace.buffer)),
      stages: stages.map(s => ({{
        pts: u8ToB64(new Uint8Array(s.pts.buffer)),
        col: u8ToB64(s.col),
        bri: u8ToB64(s.bri),
        tStart: s.tStart,
        tFormed: s.tFormed,
        tEnd: s.tEnd,
        shimmer: s.shimmer,
      }})),
    }};
    let docHtml = "<!DOCTYPE html>\\n" + document.documentElement.outerHTML;
    docHtml = docHtml.replace(/const D = \\{{.*?\\}};/s, () => "const D = " + JSON.stringify(outD) + ";");
    docHtml = docHtml.replace(/const AUDIO_URI = .*?;/, () => "const AUDIO_URI = " + JSON.stringify(customAudioUri || null) + ";");
    const blob = new Blob([docHtml], {{ type: "text/html;charset=utf-8" }});
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "drone_show_custom.html";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
    exportStatus.style.display = "block";
    exportStatus.textContent = "Downloaded drone_show_custom.html";
  }};

  if (D.studioMode === false) {{
    drawer.remove();
    btnSettings.style.display = "none";
    btnPhoto.style.display = "none";
  }}

  btnPlay.onclick = togglePlay;
  btnRestart.onclick = resetShow;
  btnLoop.onclick = () => {{ loop = !loop; syncUi(); saveSettings(); }};
  btnShot.onclick = saveShot;
  btnCam.onclick = resetCam;
  btnFull.onclick = toggleFull;
  btnHide.onclick = () => toggleHud(true);
  wakeBtn.onclick = () => toggleHud(false);
  btnMute.onclick = () => {{
    if (audioEl) {{
      audioEl.muted = !audioEl.muted;
      btnMute.textContent = audioEl.muted ? "Unmute" : "Mute";
    }} else {{
      sfxOn = !sfxOn;
      wakeAudio();
      btnMute.textContent = sfxOn ? "SFX: On" : "SFX: Off";
      btnMute.classList.toggle("active", sfxOn);
      if (humGain && audioCtx) humGain.gain.setTargetAtTime(sfxOn && !paused ? 0.022 : 0.0, audioCtx.currentTime, 0.1);
    }}
  }};
  scrub.oninput = () => seekTo((scrub.value / 1000) * totalDuration);

  // Mouse/touch 3D orbit & wheel/pinch zoom
  let dragActive = false, dragMoved = 0, lastX = 0, lastY = 0, pinchDist = 0;
  cv.style.touchAction = "none";
  cv.addEventListener("pointerdown", (e) => {{
    wakeAudio();
    if (e.pointerType === "touch" && pinchDist > 0) return;
    dragActive = true;
    dragMoved = 0;
    lastX = e.clientX;
    lastY = e.clientY;
    cv.setPointerCapture(e.pointerId);
  }});
  cv.addEventListener("pointermove", (e) => {{
    if (!dragActive || pinchDist > 0) return;
    const dx = e.clientX - lastX;
    const dy = e.clientY - lastY;
    lastX = e.clientX;
    lastY = e.clientY;
    dragMoved += Math.hypot(dx, dy);
    camYaw += dx * 0.0055;
    camPitch = Math.max(-1.2, Math.min(1.2, camPitch + dy * 0.0055));
    if (paused) renderFrame(t, 0);
  }});
  cv.addEventListener("pointerup", (e) => {{
    if (!dragActive) return;
    dragActive = false;
    if (dragMoved < 6 && pinchDist === 0) {{
      if (audioEl && audioEl.paused && !paused) audioEl.play().catch(() => {{}});
      togglePlay();
    }}
  }});
  cv.addEventListener("pointercancel", () => {{ dragActive = false; }});
  cv.addEventListener("wheel", (e) => {{
    e.preventDefault();
    camZoom = Math.max(0.45, Math.min(2.8, camZoom * Math.exp(-e.deltaY * 0.001)));
    if (paused) renderFrame(t, 0);
  }}, {{ passive: false }});
  cv.addEventListener("touchstart", (e) => {{
    if (e.touches.length === 2) {{
      dragActive = false;
      pinchDist = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
    }}
  }}, {{ passive: true }});
  cv.addEventListener("touchmove", (e) => {{
    if (e.touches.length === 2 && pinchDist > 0) {{
      e.preventDefault();
      const d = Math.hypot(e.touches[0].clientX - e.touches[1].clientX, e.touches[0].clientY - e.touches[1].clientY);
      camZoom = Math.max(0.45, Math.min(2.8, camZoom * (d / pinchDist)));
      pinchDist = d;
      if (paused) renderFrame(t, 0);
    }}
  }}, {{ passive: false }});
  cv.addEventListener("touchend", (e) => {{
    if (e.touches.length < 2) pinchDist = 0;
  }});

  window.addEventListener("keydown", (e) => {{
    if (e.target && (e.target.tagName === "INPUT" || e.target.tagName === "SELECT" || e.target.tagName === "TEXTAREA")) return;
    if (e.code === "Space") {{ e.preventDefault(); togglePlay(); }}
    else if (e.key === "r" || e.key === "R") resetShow();
    else if (e.key === "c" || e.key === "C") resetCam();
    else if ((e.key === "g" || e.key === "G") && D.studioMode !== false) toggleDrawer();
    else if (e.key === "f" || e.key === "F") toggleFull();
    else if (e.key === "s" || e.key === "S") saveShot();
    else if (e.key === "l" || e.key === "L") {{ loop = !loop; syncUi(); }}
    else if (e.key === "h" || e.key === "H") toggleHud();
    else if (e.key === "m" || e.key === "M") btnMute.click();
    else if (e.key === "ArrowLeft") seekTo(t - 2);
    else if (e.key === "ArrowRight") seekTo(t + 2);
  }});

  function tick(now) {{
    const dt = Math.min(0.05, Math.max(0, (now - lastTs) / 1000));
    lastTs = now;
    if (!paused) {{
      t += dt;
      if (recActive) exportStatus.textContent = `Recording ${{Math.min(100, Math.round((t / totalDuration) * 100))}}%...`;
      if (t >= totalDuration) {{
        if (recActive && recorder && recorder.state === "recording") {{
          recorder.stop();
        }}
        if (loop && !recActive) {{
          resetShow();
        }} else {{
          t = totalDuration;
          paused = true;
          if (audioEl) audioEl.pause();
        }}
      }}
      renderFrame(t, dt);
      syncUi();
    }}
    requestAnimationFrame(tick);
  }}

  loadSettings();
  syncUi();
  requestAnimationFrame(tick);
}})();
</script>
</body>
</html>
"""

    with open(args.export, "w", encoding="utf-8") as f:
        f.write(html)
    size_kb = os.path.getsize(args.export) / 1024
    print(f"\r  done -> {args.export} ({size_kb:.0f} KB)          ")
