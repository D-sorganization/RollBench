"""Capture workers and the local session. Live timestamps are host receipt times."""

import json
import os
import queue
import threading
import time
import uuid
from collections import deque
from datetime import UTC, datetime
from pathlib import Path

import cv2
import numpy as np

from . import demo
from .gspro import Link
from .measure import Tracker
from .vision import Detector, Geometry

ROOT = Path(__file__).resolve().parent.parent
VIDEOS = ROOT / "videos"
PROFILE = ROOT / "alignment.json"
MODES = {
    "720p200": (1280, 720, 200),
    "1200p120": (1920, 1200, 120),
    "1080p120": (1920, 1080, 120),
    "720p120": (1280, 720, 120),
    "720p60": (1280, 720, 60),
    "vga200": (640, 480, 200),
    "default": None,
}
cv2.setNumThreads(1)


def clips():
    return sorted(
        p.name
        for p in VIDEOS.iterdir()
        if p.is_file()
        and not p.is_symlink()
        and p.suffix.lower() in (".mov", ".mp4", ".avi", ".mkv", ".m4v")
    )


def camera(settings):
    index = int(settings.get("index", 0))
    if not 0 <= index <= 24:
        raise ValueError("Choose a camera index from 0 to 24.")
    backend = cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY
    cap = cv2.VideoCapture(index, backend)
    if not cap.isOpened():
        raise ValueError(
            f"Cannot open camera {index}. Check the index, Windows permissions and other camera apps."
        )
    mode = MODES[settings["mode"]]
    if mode:
        w, h, hz = mode
        fmt = settings.get("fmt", "MJPG")
        if fmt not in ("YUY2", "MJPG"):
            raise ValueError("Bad pixel format")
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*fmt))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
        cap.set(cv2.CAP_PROP_FPS, hz)
    ev = settings.get("exposure", "keep")
    if os.name == "nt" and ev != "keep":
        cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)
        cap.set(cv2.CAP_PROP_EXPOSURE, int(ev))
    return cap


def driver(cap):
    code = int(cap.get(cv2.CAP_PROP_FOURCC))
    fmt = "".join(chr((code >> (8 * i)) & 255) for i in range(4))
    if not fmt.isprintable():
        fmt = "unknown format"
    return f"{fmt} · driver {cap.get(cv2.CAP_PROP_FPS):.1f} fps · exposure {cap.get(cv2.CAP_PROP_EXPOSURE):g}"


class Session:
    def __init__(self):
        self.lock = threading.RLock()
        self.switch = threading.Lock()
        self.gs = Link()
        self.worker = None
        self.halt = threading.Event()
        self.shots = []
        self.source = "idle"
        self.level = 175
        self.clear()

    def clear(self):
        self.frame = self.det = self.g = self.profile = None
        self.tr = Tracker()
        self.balls = []
        self.head = None
        self.error = ""
        self.info = ""
        self.ended = False
        self.t = 0
        self.drops = 0
        self.times = deque(maxlen=500)
        self.auto = False
        self.arm_expiration = 0
        self.invert = False
        self.last_live = None
        self.origin_time = 0
        self.gs.ready = self.gs.detected = False

    def start(self, settings):
        with self.switch:
            self.halt.set()
            if self.worker:
                self.worker.join(3)
                if self.worker.is_alive():
                    raise ValueError(
                        "Waiting for the camera driver to release. Retry shortly."
                    )
            with self.lock:
                self.clear()
                self.halt = threading.Event()
                self.source = settings["source"]
                self.settings = settings.copy()
                if self.source != "camera":
                    self.gs.close()
                if self.source == "idle":
                    return
                if self.source == "demo":
                    self.configure(demo.profile(), demo.ZERO)
                self.worker = threading.Thread(target=self.run, daemon=True)
                self.worker.start()

    def configure(self, profile, zero=None):
        geometry = Geometry(**profile)
        self.g = geometry
        self.profile = profile
        self.det = Detector(geometry, self.level if self.source != "demo" else 175)
        self.tr = Tracker(zero)
        self.last_live = None
        self.auto = False

    def calibrate(self, d):
        if self.source not in ("camera", "file") or self.frame is None:
            raise ValueError("Open a camera or clip first.")
        shape = list(self.frame.shape[1::-1])
        if d.get("reuse"):
            if not PROFILE.exists():
                raise ValueError("No saved alignment yet.")
            data = json.loads(PROFILE.read_text())
            if data["size"] != shape:
                raise ValueError("Resolution changed. Recalibrate.")
        else:
            data = {
                "size": shape,
                "clicks": d["clicks"],
                "height": float(d["height"]),
                "dot_height": float(d["dot_height"]),
                "baseline": float(d["baseline"]),
            }
        self.configure(data)
        if self.source == "camera":
            PROFILE.write_text(json.dumps(data, indent=2))
        self.error = ""

    def action(self, d):
        op = d["op"]
        if op == "start":
            self.start(d)
            return
        with self.lock:
            if op == "calibrate":
                self.calibrate(d)
            elif op == "level":
                self.level = max(35, min(250, int(d["value"])))
                if self.det and self.source != "demo":
                    self.det.level = self.level
                    self.tr = Tracker(self.tr.zero)
                    self.auto = False
                    self.last_live = None
            elif op == "zero":
                if not self.det or self.source != "camera" or self.ended:
                    raise ValueError("Calibrate a live view first.")
                self.tr.set_zero(self.t)
                self.auto = False
            elif op == "connect":
                if self.source != "camera" or self.ended or self.frame is None:
                    raise ValueError("Start a live camera first.")
                self.gs.connect()
                self.auto = False
            elif op == "disconnect":
                self.gs.close()
                self.auto = False
            elif op == "invert":
                self.invert = bool(d["value"])
            elif op == "auto":
                if d["value"] and not self.allowed():
                    raise ValueError("Calibrate, connect and select PT first.")
                if d["value"] and self.tr.phase == "Tracking":
                    raise ValueError("Wait until this stroke ends before arming.")
                self.auto = bool(d["value"])
                self.arm_expiration = time.monotonic() + 60
            elif op == "send":
                if (
                    not self.allowed()
                    or not self.last_live
                    or self.last_live["id"] != d["id"]
                ):
                    raise ValueError(
                        "Only the most recent live putt can be submitted when PT is selected."
                    )
                if time.monotonic() - self.origin_time > 60:
                    raise ValueError("Live shot expired after 60 seconds.")
                self.auto = False
                self.gs.send(self.last_live, self.invert)
            else:
                raise ValueError("Unknown command")

    def allowed(self):
        state = self.gs.state()
        return bool(
            self.g
            and self.source == "camera"
            and not self.ended
            and state["connected"]
            and state["club"] in ("PT", "PUTTER")
        )

    def record(self, shot):
        if shot is None:
            return
        shot.update(
            id=uuid.uuid4().hex,
            idx=len(self.shots) + 1,
            source=self.source,
            date=datetime.now(UTC).isoformat(timespec="seconds"),
            calibration=self.profile,
            threshold=self.det.level,
            check_mm=self.g.check,
            capture=self.info,
            queue_drops=self.drops,
            settings=self.settings,
        )
        self.shots.append(shot)
        if self.source == "camera":
            self.last_live = shot
            self.origin_time = time.monotonic()
            if self.auto and time.monotonic() < self.arm_expiration:
                self.auto = False
                if self.allowed():
                    try:
                        self.gs.send(shot, self.invert)
                    except (ValueError, OSError) as e:
                        self.error = str(e)
                else:
                    self.error = "Arm cancelled. Putter or connection lost."

    def process(self, frame, t):
        with self.lock:
            self.t = t
            self.times.append(t)
            self.frame = frame
            if self.det:
                self.balls, self.head = self.det.find(frame)
                result = self.tr.feed(t, self.balls, self.head)
                # Do not offer the preceding shot if the latest attempt is rejected.
                if self.tr.phase == "Tracking":
                    self.last_live = None
                self.record(result)
            self.gs.ready = self.allowed()
            self.gs.detected = self.gs.ready and self.tr.phase == "Ready"
            if self.auto and (
                not self.gs.ready or time.monotonic() >= self.arm_expiration
            ):
                self.auto = False

    def capture_live(self, cap):
        frames = queue.Queue(maxsize=6)

        def read():
            try:
                while not self.halt.is_set():
                    ok, img = cap.read()
                    stamp = time.perf_counter()
                    if not ok:
                        break
                    if frames.full():
                        try:
                            frames.get_nowait()
                            self.drops += 1
                        except queue.Empty:
                            pass
                    frames.put_nowait((img, stamp))
            finally:
                cap.release()

        grab = threading.Thread(target=read, daemon=True)
        grab.start()
        try:
            while not self.halt.is_set():
                try:
                    img, t = frames.get(timeout=0.25)
                except queue.Empty:
                    if not grab.is_alive():
                        raise ValueError(
                            "Camera stopped delivering frames. Try default mode or another USB port."
                        )
                    continue
                self.process(img, t)
        finally:
            self.halt.set()
            grab.join()

    def run(self):
        cap = None
        try:
            if self.source == "demo":
                mat = demo.make_mat()
                hz = 120
                self.info = "Synthetic frames · 120 fps timebase"
                for i in range(-180, 29):
                    if self.halt.wait(1 / hz):
                        return
                    t = i / hz
                    self.process(demo.render(mat, t), t)
            elif self.source == "file":
                name = self.settings["name"]
                if name not in clips():
                    raise ValueError("Put a clip in the videos folder, then refresh.")
                cap = cv2.VideoCapture(str(VIDEOS / name))
                if not cap.isOpened():
                    raise ValueError(
                        "The video cannot be decoded. Try H.264 MP4 or MJPEG AVI."
                    )
                hz = float(self.settings.get("fps", 0)) or cap.get(cv2.CAP_PROP_FPS)
                if not 10 <= hz <= 1000:
                    raise ValueError("Specify the physical frame rate for this clip.")
                self.info = f"{name} · {hz:g} fps timebase"
                i = 0
                while not self.halt.is_set():
                    ok, img = cap.read()
                    if not ok:
                        if not i:
                            raise ValueError("No frames decoded.")
                        break
                    if i == 0:
                        with self.lock:
                            self.frame = img
                        while self.det is None:
                            if self.halt.wait(0.05):
                                return
                    self.process(img, i / hz)
                    i += 1
                    self.halt.wait(min(1 / hz, 0.025))
            elif self.source == "camera":
                live = camera(self.settings)
                self.info = driver(live)
                self.capture_live(live)
                return
            else:
                raise ValueError("Unknown source")
            with self.lock:
                self.record(self.tr.finish())
        except (
            ValueError,
            KeyError,
            OSError,
            TypeError,
            ArithmeticError,
            RuntimeError,
            cv2.error,
        ) as e:
            self.error = str(e)
        finally:
            if cap:
                cap.release()
            with self.lock:
                self.ended = True
                self.auto = False
                self.gs.ready = self.gs.detected = False
                if self.source == "camera":
                    self.gs.close()

    def preview(self):
        with self.lock:
            frame, balls, head = self.frame, self.balls, self.head
        if frame is None:
            return None
        scale = min(1, 1120 / frame.shape[1])
        img = (
            cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
            if scale < 1
            else frame.copy()
        )

        def px(p):
            return tuple(round(a * scale) for a in p)

        for ball in balls:
            cv2.drawMarker(img, px(ball[2:]), (12, 212, 255), cv2.MARKER_CROSS, 22, 2)
        if head:
            cv2.line(img, px(head[3]), px(head[4]), (255, 228, 70), 2)
            for pt in head[3:]:
                cv2.circle(img, px(pt), 10, (255, 228, 70), 1)
        return cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 89])[1].tobytes()

    def state(self):
        with self.lock:
            ticks = np.diff(list(self.times)[-200:])
            hz = (
                float(1 / np.mean(ticks))
                if len(ticks) > 1 and np.mean(ticks) > 0
                else 0
            )
            jitter = float(np.std(ticks) * 1000) if len(ticks) > 1 else 0
            state = self.gs.state()
            valid = (
                self.last_live
                and self.last_live["id"] not in self.gs.used
                and time.monotonic() - self.origin_time < 60
            )
            yaw = (
                [
                    r - self.tr.zero
                    for t, x, y, r in self.tr.history
                    if self.tr.zero is not None and self.t - t <= 0.4
                ]
                if self.head
                else []
            )
            return {
                "yaw": float(np.median(yaw)) if len(yaw) >= 6 else None,
                "yaw_sd": float(np.std(yaw)) if len(yaw) >= 6 else None,
                "source": self.source,
                "ended": self.ended,
                "phase": self.tr.phase if self.g else "Align",
                "note": self.tr.note
                if self.g
                else "Select the eight calibration marks on the camera image.",
                "info": self.info,
                "error": self.error,
                "fps": hz,
                "jitter": jitter,
                "drops": self.drops,
                "size": list(self.frame.shape[1::-1])
                if self.frame is not None
                else None,
                "level": self.level,
                "zero": self.tr.zero,
                "check": self.g.check if self.g else None,
                "k": self.g.k if self.g else None,
                "scale": self.g.pxmm if self.g else None,
                "saved": PROFILE.exists(),
                "dots": bool(self.head),
                "balls": len(self.balls),
                "gs": state,
                "allowed": self.allowed(),
                "auto": self.auto,
                "invert": self.invert,
                "candidate": self.last_live["id"] if valid else None,
                "count": len(self.shots),
            }
