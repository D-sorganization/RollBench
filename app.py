"""Run with Python 3.11 or 3.12. No public network services or external assets."""

import argparse
import csv
import io
import json
import secrets
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import cv2

from rollbench.session import ROOT, Session, clips

COLUMNS = [
    "idx",
    "source",
    "date",
    "mps",
    "gates_mps",
    "mph",
    "hla",
    "offset_10ft",
    "face",
    "path",
    "face_path",
    "address",
    "head_mps",
    "back_mm",
    "back_ms",
    "forward_ms",
    "tempo",
    "frames",
    "fps",
    "span_mm",
    "first_mm",
    "last_mm",
    "line_rms",
    "speed_rms",
    "gap_ms",
    "check_mm",
    "zero",
    "queue_drops",
    "club_note",
]


def export_csv(shots):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=COLUMNS, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(shots)
    return stream.getvalue().encode("utf-8-sig")


class Local(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def reply(self, body, mime="application/json", code=200):
        if not isinstance(body, bytes):
            body = json.dumps(body, allow_nan=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def do_GET(self):
        if self.headers.get("Host") != self.server.host:
            return self.send_error(403)
        s = self.server.session
        path = urlsplit(self.path).path
        if path == "/":
            html = (ROOT / "panel.html").read_text(encoding="utf-8")
            return self.reply(
                html.replace("__NONCE__", self.server.token).encode(),
                "text/html; charset=utf-8",
            )
        if path == "/state":
            return self.reply(s.state())
        if path == "/clips":
            return self.reply(clips())
        if path == "/frame":
            img = s.preview()
            return self.reply(img, "image/jpeg") if img else self.reply(b"", code=204)
        if path == "/guide":
            guide = ROOT / "docs" / "RollBench-Guide.pdf"
            if not guide.exists():
                return self.reply(
                    b"Guide PDF is a release artifact and is not tracked in this checkout.",
                    "text/plain; charset=utf-8",
                    code=404,
                )
            return self.reply(guide.read_bytes(), "application/pdf")
        if path in ("/session.csv", "/session.json"):
            with s.lock:
                shots = s.shots.copy()
            if path.endswith("csv"):
                return self.reply(export_csv(shots), "text/csv; charset=utf-8")
            return self.reply(shots)
        self.send_error(404)

    def do_POST(self):
        if (
            self.path != "/control"
            or self.headers.get("Host") != self.server.host
            or self.headers.get("Origin") != "http://" + self.server.host
            or self.headers.get("X-Session") != self.server.token
        ):
            return self.send_error(403)
        try:
            n = int(self.headers.get("Content-Length", 0))
            if not 0 < n < 8192:
                raise ValueError("Invalid request length")
            self.server.session.action(json.loads(self.rfile.read(n)))
            self.reply({"ok": True})
        except (
            ValueError,
            KeyError,
            OSError,
            TypeError,
            ArithmeticError,
            cv2.error,
        ) as e:
            self.reply({"error": str(e)}, code=400)


def serve(session, port=0):
    server = ThreadingHTTPServer(("127.0.0.1", port), Local)
    server.token = secrets.token_urlsafe(32)
    server.session = session
    server.host = "127.0.0.1:" + str(server.server_port)
    return server


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--port", type=int, default=0)
    args = p.parse_args()
    session = Session()
    server = serve(session, args.port)
    url = "http://" + server.host
    print(
        "RollBench is running at "
        + url
        + "\nClose this window or press Ctrl+C to stop capture.",
        flush=True,
    )
    session.start({"source": "demo"})
    if not args.no_browser:
        threading.Timer(0.4, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        session.halt.set()
        session.gs.close()
        server.server_close()


if __name__ == "__main__":
    main()
