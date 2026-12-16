#!/usr/bin/env python3
"""Control a Linux (X11) PC from a browser on the same network."""
import argparse, hmac, json, os, secrets, shutil, subprocess, sys, tempfile, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOKEN_FILE = Path.home() / ".config" / "pc-remote" / "token"
KEYS = {"Return", "BackSpace", "Escape", "Tab", "space", "Up", "Down", "Left", "Right",
        "super", "alt+Tab", "alt+F4", "ctrl+c", "ctrl+v", "ctrl+w"}
ACTIONS = {
    "vol_up": ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "+5%"],
    "vol_down": ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "-5%"],
    "mute": ["pactl", "set-sink-mute", "@DEFAULT_SINK@", "toggle"],
    "play": ["playerctl", "play-pause"],
    "next": ["playerctl", "next"],
    "prev": ["playerctl", "previous"],
    "lock": ["loginctl", "lock-session"],
    "suspend": ["systemctl", "suspend"],
    "reboot": ["systemctl", "reboot"],
    "poweroff": ["systemctl", "poweroff"],
}
failures = {}
allow_shell = False


def load_token():
    if not TOKEN_FILE.exists():
        TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_urlsafe(24))
    return TOKEN_FILE.read_text().strip()


def install(args):
    """Start the server automatically at every desktop login."""
    def quote(s):
        s = str(s)
        for ch in ('\\', '"', '`', '$'):
            s = s.replace(ch, '\\' + ch)
        return '"' + s.replace('\\', '\\\\').replace('%', '%%') + '"'

    cmd = [quote(sys.executable), quote(ROOT / "server.py"),
           "--host", quote(args.host), "--port", str(args.port)]
    if args.allow_shell:
        cmd.append("--allow-shell")
    entry = Path.home() / ".config" / "autostart" / "pc-remote.desktop"
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_text("[Desktop Entry]\nType=Application\nName=PC Remote\n"
                     f"Exec={' '.join(cmd)}\n")
    print(f"Auto-start enabled: {entry}\nToken: {load_token()}")
    print("Log out and in again, or run: python3 server.py")


def run(cmd, timeout=15):
    if not shutil.which(cmd[0]):
        raise RuntimeError(f"{cmd[0]} is not installed")
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        raise RuntimeError(p.stderr.strip() or f"{cmd[0]} failed")
    return p.stdout


def screenshot():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "s.jpg")
        run(["scrot", "-q", "60", path])
        return Path(path).read_bytes()


def handle(route, data):
    if route == "/api/move":
        dx, dy = (max(-500, min(500, int(data[k]))) for k in ("dx", "dy"))
        run(["xdotool", "mousemove_relative", "--", str(dx), str(dy)])
    elif route == "/api/click":
        button = int(data["button"])
        if button not in (1, 2, 3, 4, 5):
            raise ValueError("bad button")
        run(["xdotool", "click", str(button)])
    elif route == "/api/type":
        run(["xdotool", "type", "--delay", "10", "--", str(data["text"])[:1000]])
    elif route == "/api/key":
        if data["key"] not in KEYS:
            raise ValueError("key not allowed")
        run(["xdotool", "key", data["key"]])
    elif route == "/api/action":
        run(ACTIONS[data["name"]])
    elif route == "/api/shell":
        if not allow_shell:
            raise PermissionError("shell disabled; restart with --allow-shell")
        p = subprocess.run(str(data["cmd"]), shell=True, capture_output=True,
                           text=True, errors="replace", timeout=30)
        return {"output": (p.stdout + p.stderr)[-20000:], "code": p.returncode}
    else:
        raise LookupError("unknown route")
    return {"ok": True}


class Handler(BaseHTTPRequestHandler):
    token = ""
    timeout = 30

    def send(self, code, body, ctype="application/json"):
        if isinstance(body, dict):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def authed(self):
        ip = self.client_address[0]
        count, since = failures.get(ip, (0, time.time()))
        if time.time() - since > 300:
            count, since = 0, time.time()
        if count >= 10:
            self.send(429, {"error": "too many attempts, wait 5 minutes"})
            return False
        given = self.headers.get("X-Token", "").encode()
        if hmac.compare_digest(given, self.token.encode()):
            return True
        failures[ip] = (count + 1, since)
        self.send(401, {"error": "wrong token"})
        return False

    def do_GET(self):
        if self.path == "/":
            self.send(200, (ROOT / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/ping":
            if self.authed():
                self.send(200, {"ok": True})
        elif self.path == "/api/screen":
            if self.authed():
                try:
                    self.send(200, screenshot(), "image/jpeg")
                except Exception as e:
                    self.send(500, {"error": str(e)})
        else:
            self.send(404, {"error": "not found"})

    def do_POST(self):
        if not self.authed():
            return
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 <= size <= 10000:
                raise ValueError("bad request size")
            self.send(200, handle(self.path, json.loads(self.rfile.read(size) or b"{}")))
        except PermissionError as e:
            self.send(403, {"error": str(e)})
        except Exception as e:
            self.send(400, {"error": str(e)})


def main():
    global allow_shell
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--allow-shell", action="store_true", help="enable remote commands")
    ap.add_argument("--install", action="store_true", help="start at every login")
    args = ap.parse_args()
    if args.install:
        return install(args)
    allow_shell = args.allow_shell
    Handler.token = load_token()
    print(f"Open http://<pc-ip>:{args.port}\nToken: {Handler.token}", flush=True)
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
