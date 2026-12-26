"""GSPro Open Connect v1. One local connection. No replay on a lost ACK."""

import codecs
import json
import math
import socket
import threading
import time


def packet(number, shot=None, invert=False, ready=False, detected=False):
    has = shot is not None
    packet = {
        "DeviceID": "RollBench 0.1",
        "Units": "Yards",
        "ShotNumber": number,
        "APIversion": "1",
        "ShotDataOptions": {
            "ContainsBallData": has,
            "ContainsClubData": False,
            "LaunchMonitorIsReady": bool(has or ready),
            "LaunchMonitorBallDetected": bool(has or detected),
            "IsHeartBeat": not has,
        },
    }
    if has:
        mph, angle = shot["mph"], shot["hla"]
        if not (
            math.isfinite(mph)
            and 0.5 <= mph <= 15
            and math.isfinite(angle)
            and abs(angle) <= 18
        ):
            raise ValueError("Ball speed or angle outside the putting range.")
        # Zeroes are protocol placeholders. No loft or spin is measured.
        packet["BallData"] = {
            "Speed": round(mph, 4),
            "SpinAxis": 0.0,
            "TotalSpin": 0.0,
            "HLA": round(-angle if invert else angle, 4),
            "VLA": 0.0,
        }
    return packet


class Stream:
    """Handle partial UTF-8, concatenated and newline-delimited JSON messages."""

    def __init__(self):
        self.text = ""
        self.decode = codecs.getincrementaldecoder("utf8")()
        self.parser = json.JSONDecoder()

    def feed(self, chunk):
        self.text += self.decode.decode(chunk)
        if len(self.text) > 65536:
            raise ValueError("Invalid GSPro reply")
        while self.text.lstrip():
            self.text = self.text.lstrip()
            try:
                msg, end = self.parser.raw_decode(self.text)
            except json.JSONDecodeError:
                break
            self.text = self.text[end:]
            if not isinstance(msg, dict):
                raise TypeError("Expected a JSON object")
            yield msg


class Link:
    def __init__(self, port=921):
        self.port = port
        self.lock = threading.RLock()
        self.number = 0
        self.used = set()
        self.sock = None
        self.club = ""
        self.note = "Offline. Analysis only."
        self.pending = None
        self.ready = self.detected = False

    def state(self):
        with self.lock:
            return {
                "connected": self.sock is not None,
                "club": self.club,
                "note": self.note,
                "number": self.number,
                "pending": self.pending is not None,
            }

    def close(self, note="Disconnected"):
        with self.lock:
            sock, self.sock = self.sock, None
            self.club = ""
            if self.pending is not None:
                note += " · Receipt uncertain. Check GSPro."
            self.pending = None
            self.note = note
            if sock:
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                sock.close()

    def connect(self):
        with self.lock:
            self.close()
            s = socket.create_connection(("127.0.0.1", self.port), timeout=1.5)
            s.settimeout(0.2)
            self.sock = s
            self.note = "Connected. Select PT in GSPro."
            threading.Thread(target=self.listen, args=(s,), daemon=True).start()

    def write(self, obj):
        self.sock.sendall(
            json.dumps(obj, separators=(",", ":"), allow_nan=False).encode("ascii")
        )

    def send(self, shot, invert=False):
        with self.lock:
            if shot.get("source") != "camera":
                raise ValueError("Only a live camera putt can be sent.")
            if self.sock is None or self.club not in ("PT", "PUTTER"):
                raise ValueError("Connect and select the putter in GSPro first.")
            if self.pending is not None:
                raise ValueError("Waiting for the previous response.")
            if shot["id"] in self.used:
                raise ValueError("This putt has already been submitted.")
            data = packet(self.number + 1, shot, invert)
            self.used.add(shot["id"])
            self.number += 1
            self.pending = time.monotonic()
            self.note = f"Shot {self.number} submitted. Waiting for GSPro."
            try:
                self.write(data)
            except OSError:
                self.close("Write failed")
                raise

    def listen(self, s):
        stream = Stream()
        beat = 0
        try:
            while True:
                with self.lock:
                    if s is not self.sock:
                        return
                    now = time.monotonic()
                    if self.pending is not None and now - self.pending > 4:
                        self.close("Response timed out")
                        return
                    if now - beat > 2 and self.pending is None:
                        self.write(
                            packet(
                                self.number, ready=self.ready, detected=self.detected
                            )
                        )
                        beat = now
                try:
                    chunk = s.recv(8192)
                except TimeoutError:
                    continue
                if not chunk:
                    raise ConnectionError("GSPro closed the socket")
                for msg in stream.feed(chunk):
                    with self.lock:
                        if s is not self.sock:
                            return
                        code = int(msg.get("Code", 0))
                        if code == 201:
                            self.club = str(
                                msg.get("Player", {}).get("Club", "")
                            ).upper()
                            if self.pending is None:
                                self.note = (
                                    "Putter selected"
                                    if self.club in ("PT", "PUTTER")
                                    else "Waiting for PT"
                                )
                        elif code == 200 and self.pending is not None:
                            self.note = f"200 received after shot {self.number}. Verify in GSPro."
                            self.pending = None
                        elif code >= 400:
                            self.note = (
                                f"GSPro error {code} · "
                                + str(msg.get("Message", ""))[:130]
                            )
                            self.pending = None
        except (OSError, ValueError, TypeError, AttributeError) as e:
            with self.lock:
                if self.sock is s:
                    self.close(str(e))
