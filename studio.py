"""Built-in local Web Studio server for Drone Show (zero external dependencies)."""
import html
import os
import subprocess
import sys
import tempfile
from email.parser import BytesParser
from email.policy import default
from http.server import BaseHTTPRequestHandler, HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))

STUDIO_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Drone Show — Web Studio</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    min-height: 100vh;
    background: radial-gradient(circle at top, #12183a 0%, #050712 65%);
    color: #eef2ff;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }
  .card {
    width: min(640px, 100%);
    background: rgba(15, 20, 42, 0.85);
    border: 1px solid rgba(255, 255, 255, 0.14);
    border-radius: 18px;
    padding: 24px;
    box-shadow: 0 24px 60px rgba(0, 0, 0, 0.6);
  }
  h1 { font-size: 22px; margin-bottom: 6px; }
  .sub { font-size: 13px; color: #94a3b8; margin-bottom: 18px; }
  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
    gap: 12px;
    margin-bottom: 14px;
  }
  label { display: flex; flex-direction: column; gap: 5px; font-size: 12px; color: #cbd5e1; font-weight: 600; }
  input, select {
    background: rgba(255, 255, 255, 0.07);
    color: #f8fafc;
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-radius: 8px;
    padding: 9px 10px;
    font-size: 14px;
  }
  select option { background: #0d1228; color: #f8fafc; }
  .full { grid-column: 1 / -1; }
  .actions { display: flex; gap: 10px; margin-top: 8px; }
  button {
    flex: 1;
    background: linear-gradient(135deg, #3b82f6, #6366f1);
    color: #fff;
    border: none;
    border-radius: 10px;
    padding: 12px 16px;
    font-size: 15px;
    font-weight: 700;
    cursor: pointer;
  }
  button:hover { opacity: 0.94; }
  .note { margin-top: 10px; font-size: 12px; color: #94a3b8; text-align: center; }
</style>
</head>
<body>
<div class="card">
  <h1>Drone Show Studio</h1>
  <p class="sub">Upload a photo (or leave empty to use the newest photo in the folder) and generate an interactive 3D show.</p>
  <form method="POST" action="/generate" enctype="multipart/form-data">
    <div class="grid">
      <label class="full">
        Photo (optional)
        <input type="file" name="photo" accept="image/*" />
      </label>
      <label>
        Theme
        <select name="theme">
          <option value="classic">Classic</option>
          <option value="aurora" selected>Aurora</option>
          <option value="cyberpunk">Cyberpunk</option>
          <option value="sunset">Sunset</option>
          <option value="ice">Ice</option>
        </select>
      </label>
      <label>
        Formation
        <select name="formation">
          <option value="sphere">Sphere</option>
          <option value="torus">Torus</option>
          <option value="galaxy">Galaxy</option>
          <option value="starburst">Starburst</option>
        </select>
      </label>
      <label>
        Morph Pattern
        <select name="morph">
          <option value="top-down">Top-Down</option>
          <option value="center-out">Center-Out</option>
          <option value="radial">Radial</option>
          <option value="spiral">Spiral</option>
          <option value="wave">Wave</option>
        </select>
      </label>
      <label>
        Shimmer
        <select name="shimmer">
          <option value="down">Down</option>
          <option value="radial">Radial</option>
          <option value="wave">Wave</option>
        </select>
      </label>
      <label>
        Stage
        <select name="stage">
          <option value="city">City</option>
          <option value="lake">Lake Reflection</option>
          <option value="mountains">Mountains</option>
          <option value="none">None</option>
        </select>
      </label>
      <label>
        Intro
        <select name="intro">
          <option value="none">None</option>
          <option value="countdown">Countdown 3-2-1</option>
          <option value="heart">3D Heart</option>
          <option value="helix">DNA Helix</option>
        </select>
      </label>
      <label>
        Drone Colors
        <select name="color">
          <option value="warm">Warm</option>
          <option value="photo">Photo</option>
          <option value="white">White</option>
        </select>
      </label>
      <label>
        Drones
        <select name="drones">
          <option value="4500">4,500 (Fast)</option>
          <option value="7000" selected>7,000 (Standard)</option>
          <option value="10000">10,000 (High)</option>
        </select>
      </label>
      <label>
        Portrait Caption (optional)
        <input type="text" name="text" placeholder="e.g. HELLO" />
      </label>
      <label>
        Finale Message (optional)
        <input type="text" name="finale" placeholder="e.g. THANK YOU" />
      </label>
    </div>
    <div class="actions">
      <button type="submit">Generate &amp; Preview</button>
    </div>
    <p class="note">Output opens directly as an interactive 3D HTML5 Canvas show.</p>
  </form>
</div>
</body>
</html>
"""


def _parse_multipart(content_type, body):
    raw = b"Content-Type: " + content_type.encode("latin-1") + b"\r\nMIME-Version: 1.0\r\n\r\n" + body
    msg = BytesParser(policy=default).parsebytes(raw)
    fields, files = {}, {}
    if msg.is_multipart():
        for part in msg.iter_parts():
            name = part.get_param("name", header="content-disposition")
            filename = part.get_filename()
            payload = part.get_payload(decode=True) or b""
            if filename:
                files[name] = (filename, payload)
            elif name:
                fields[name] = payload.decode("utf-8", errors="replace").strip()
    return fields, files


class StudioHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(f"[studio] {self.address_string()} - {fmt % args}")

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(STUDIO_HTML.encode("utf-8"))

    def do_POST(self):
        if self.path != "/generate":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        ctype = self.headers.get("Content-Type", "")
        fields, files = _parse_multipart(ctype, body)

        with tempfile.TemporaryDirectory() as tmpdir:
            out_html = os.path.join(tmpdir, "show.html")
            cmd = [sys.executable, os.path.join(HERE, "main.py"), "--export", out_html]

            photo_info = files.get("photo")
            if photo_info and photo_info[1]:
                ext = os.path.splitext(photo_info[0])[1] or ".jpg"
                photo_path = os.path.join(tmpdir, "upload" + ext)
                with open(photo_path, "wb") as f:
                    f.write(photo_info[1])
                cmd += ["--photo", photo_path]

            for key in ("theme", "formation", "morph", "shimmer", "stage", "intro", "color", "drones"):
                val = fields.get(key)
                if val:
                    cmd += [f"--{key}", val]
            if fields.get("text"):
                cmd += ["--text", fields["text"]]
            if fields.get("finale"):
                cmd += ["--finale", fields["finale"]]

            res = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
            if res.returncode != 0 or not os.path.isfile(out_html):
                err = html.escape((res.stderr or res.stdout or "Generation failed").strip())
                self.send_response(500)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(f"<pre style='background:#111;color:#f87171;padding:20px'>{err}</pre>".encode("utf-8"))
                return

            with open(out_html, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)


def run_studio(port=8000):
    """Start the local Drone Show Web Studio server."""
    server = HTTPServer(("0.0.0.0", port), StudioHandler)
    print(f"Drone Show Studio running at http://localhost:{port}  (Press Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStudio stopped.")
        server.server_close()
