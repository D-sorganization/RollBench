import http.client
import json
import math
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

from app import export_csv, serve
from rollbench import demo, gspro, session
from rollbench.measure import Tracker, measure
from rollbench.vision import Detector, Geometry

MAT = demo.make_mat()


def fixture(fps=120, noise=False, zero=demo.ZERO, **kwargs):
    tracker = Tracker(zero)
    detector = Detector(Geometry(**demo.profile()))
    shots = []
    for i in range(-round(fps * 1.5), round(fps * 0.88)):
        t = (i + 0.34) / fps
        if noise and i % 11 == 5:
            continue
        frame = demo.render(MAT, t, **kwargs)
        if noise:
            frame = cv2.GaussianBlur(frame, (5, 5), 1.25)
            cv2.circle(frame, (750, 149), 4, (250, 250, 250), -1)
            frame = cv2.imdecode(cv2.imencode(".jpg", frame, [1, 72])[1], 1)
        s = tracker.feed(t, *detector.find(frame))
        if s:
            shots.append(s)
    return shots


class Tracking(unittest.TestCase):
    def test_known_putts(self):
        for speed, angle, fps in [
            (1.15, -3.1, 60),
            (4.2, 4.0, 200),
            (2, 0, 120),
            (0.59, 1, 120),
        ]:
            with self.subTest(speed=speed):
                shots = fixture(fps, speed=speed, hla=angle)
                self.assertEqual(len(shots), 1)
                a = shots[0]
                self.assertAlmostEqual(a["hla"], angle, delta=0.05)
                self.assertAlmostEqual(a["mps"], speed, delta=0.01)
                self.assertAlmostEqual(a["mph"], speed / 0.44704, delta=0.025)
                self.assertAlmostEqual(
                    a["gates_mps"], speed * math.cos(math.radians(angle)), delta=0.01
                )

    def test_metrics(self):
        a = fixture(200, face=-2.5, hla=-1.2)[0]
        self.assertAlmostEqual(a["face"], -2.5, delta=0.16)
        self.assertAlmostEqual(a["path"], 0.10, delta=0.18)
        self.assertAlmostEqual(a["head_mps"], 1.9 / 1.55, delta=0.045)
        self.assertAlmostEqual(a["back_mm"], 222, delta=3)
        self.assertAlmostEqual(a["forward_ms"], 290, delta=10)
        self.assertLess(a["tempo"], 2.0)
        self.assertGreater(a["tempo"], 1.5)
        self.assertAlmostEqual(a["face_path"], a["face"] - a["path"])

    def test_jpeg_blur_missing_frames_and_small_glare(self):
        s = fixture(120, noise=True, hla=2.7, speed=2.2, face=-1.3)[0]
        self.assertAlmostEqual(s["mps"], 2.2, delta=0.02)
        self.assertAlmostEqual(s["hla"], 2.7, delta=0.12)
        self.assertAlmostEqual(s["face"], -1.3, delta=0.3)

    def test_missing_head(self):
        a = fixture(head=False)[0]
        self.assertIsNone(a["face"])
        self.assertIsNone(a["path"])
        self.assertIsNone(a["tempo"])

    def test_no_zero(self):
        a = fixture(zero=None)[0]
        self.assertIsNone(a["face"])
        self.assertIsNotNone(a["path"])

    def test_slowing_ball(self):
        s = fixture(slow=0.65, speed=2)[0]
        self.assertLess(s["mps"], 2)
        self.assertGreater(s["mps"], 1.89)

    def test_no_ball_no_shot(self):
        self.assertEqual(fixture(ball=False), [])

    def test_short_curved_gapped_and_reversed_tracks(self):
        for track in [
            [(i * 0.01, i * 15, 0) for i in range(4)],
            [(i * 0.01, i * 15, 40 * (-1) ** i) for i in range(17)],
            [(i * 0.01, i * 15, 0) for i in [0, 1, 2, 3, 15, 16, 17]],
            [(i * 0.01, x, 0) for i, x in enumerate((10, 70, 60, 130, 230))],
        ]:
            with self.assertRaises(ValueError):
                measure((0, 0), track, [], None)

    def test_ambiguity(self):
        tr = Tracker()
        for i in range(60):
            tr.feed(i / 100, [(0, 0)], None)
        self.assertEqual(tr.phase, "Ready")
        tr.feed(0.60, [(0, 0), (30, 1)], None)
        self.assertEqual(tr.phase, "Waiting")
        self.assertIn("Multiple", tr.note)

    def test_bad_registration(self):
        p = demo.profile()
        p["clicks"][7] = (400, 300)
        with self.assertRaises(ValueError):
            Geometry(**p)
        p = demo.profile()
        p["clicks"][2] = p["clicks"][1]
        with self.assertRaises(ValueError):
            Geometry(**p)

    def test_rotation_and_height(self):
        p = demo.profile()
        p["clicks"] = [(960 - u, 540 - v) for u, v in p["clicks"]]
        g = Geometry(**p)
        u, v = demo.uv(100, 35, 25)
        np.testing.assert_allclose(g.point(960 - u, 540 - v, 25), (100, 35), atol=0.01)

    def test_set_zero(self):
        tr = Tracker()
        with self.assertRaises(ValueError):
            tr.set_zero(0)
        for i in range(50):
            tr.feed(i / 100, [], (-51, 0, 1.3))
        self.assertAlmostEqual(tr.set_zero(0.50), 1.3)

    def test_video_import(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(session, "VIDEOS", Path(temp)),
        ):
            output = cv2.VideoWriter(
                str(Path(temp) / "example.avi"),
                cv2.VideoWriter_fourcc(*"MJPG"),
                60,
                demo.SIZE,
            )
            self.assertTrue(output.isOpened())
            for i in range(-35, 25):
                output.write(demo.render(MAT, i / 60))
            output.release()
            s = session.Session()
            s.start({"source": "file", "name": "example.avi", "fps": 60})
            for _ in range(80):
                if s.frame is not None:
                    break
                time.sleep(0.02)
            s.action(dict(op="calibrate", **demo.profile()))
            s.worker.join(5)
            self.assertFalse(s.error)
            self.assertEqual(len(s.shots), 1)
            self.assertAlmostEqual(s.shots[0]["mps"], 1.9, delta=0.02)
            self.assertIn(b"file", export_csv(s.shots))
            self.assertFalse(s.allowed())
            json.dumps(s.shots, allow_nan=False)
            with self.assertRaises(ValueError):
                s.action({"op": "connect"})


class RepositoryIntake(unittest.TestCase):
    def test_license_keeps_main_and_archive_copyright_notices(self):
        text = (
            Path(__file__)
            .resolve()
            .parent.parent.joinpath("LICENSE")
            .read_text(encoding="utf-8")
        )
        self.assertIn("Copyright (c) 2026 D-sorganization", text)
        self.assertIn("Copyright (c) 2026 RollBench contributors", text)

    def test_panel_has_no_dead_guide_link(self):
        panel = (
            Path(__file__)
            .resolve()
            .parent.parent.joinpath("panel.html")
            .read_text(encoding="utf-8")
        )
        self.assertNotIn('href="/guide"', panel)


class Interface(unittest.TestCase):
    def test_guide_returns_404_when_guide_pdf_absent(self):
        guide = (
            Path(__file__)
            .resolve()
            .parent.parent.joinpath("docs", "RollBench-Guide.pdf")
        )
        self.assertFalse(guide.exists())
        server = serve(object())
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            conn = http.client.HTTPConnection(
                "127.0.0.1", server.server_port, timeout=5
            )
            conn.request("GET", "/guide", headers={"Host": server.host})
            response = conn.getresponse()
            body = response.read()
            conn.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
        self.assertEqual(response.status, 404)
        self.assertIn(b"not tracked in this checkout", body)

    def test_stream(self):
        s = gspro.Stream()
        self.assertEqual(list(s.feed(b'{"Co')), [])
        self.assertEqual(
            list(s.feed(b'de":200}\r\n{"Code":201}')), [{"Code": 200}, {"Code": 201}]
        )

    def test_contract(self):
        shot = {"mph": 3, "hla": 2}
        a = gspro.packet(7, shot, True)
        self.assertEqual(
            a["BallData"],
            {"Speed": 3, "HLA": -2, "TotalSpin": 0, "VLA": 0, "SpinAxis": 0},
        )
        self.assertFalse(a["ShotDataOptions"]["ContainsClubData"])
        self.assertFalse(a["ShotDataOptions"]["IsHeartBeat"])
        self.assertTrue(gspro.packet(7)["ShotDataOptions"]["IsHeartBeat"])
        for v in (float("inf"), float("nan"), 0, 15.9):
            with self.assertRaises(ValueError):
                gspro.packet(7, {"mph": v, "hla": 1})

    def test_loopback(self):
        with socket.socket() as server:
            server.bind(("127.0.0.1", 0))
            server.listen()
            server.settimeout(2)
            link = gspro.Link(server.getsockname()[1])
            link.connect()
            self.addCleanup(link.close)
            sock, _ = server.accept()
            with sock:
                sock.settimeout(2)
                f = sock.makefile("rb")

                def read():
                    stream = gspro.Stream()
                    for _ in range(6000):
                        part = f.read(1)
                        if not part:
                            break
                        for msg in stream.feed(part):
                            return msg
                    self.fail("No message")

                self.assertFalse(read()["ShotDataOptions"]["ContainsBallData"])
                shot = {"source": "camera", "id": "abc", "mph": 4.9, "hla": -2.6}
                sock.sendall(b'{"Code":201,"Player":{"Club":"DR"}}')
                time.sleep(0.06)
                with self.assertRaises(ValueError):
                    link.send(shot)
                sock.sendall(b'{"Code":201,"Pla')
                sock.sendall(b'yer":{"Club":"PT"}}')
                for i in range(100):
                    if link.state()["club"] == "PT":
                        break
                    time.sleep(0.01)
                for src in ("demo", "file"):
                    with self.assertRaises(ValueError):
                        link.send(dict(shot, source=src))
                link.send(shot)
                req = read()
                self.assertEqual(req["ShotNumber"], 1)
                self.assertEqual(req["BallData"]["HLA"], -2.6)
                sock.sendall(b'{"Code":200}')
                time.sleep(0.08)
                self.assertFalse(link.state()["pending"])
                with self.assertRaises(ValueError):
                    link.send(shot)
                link.send(dict(shot, id="def"))
                self.assertEqual(read()["ShotNumber"], 2)
                sock.sendall(b'{"Code":501,"Message":"test"}')
                time.sleep(0.08)
                self.assertIn("501", link.state()["note"])
                link.close()
                f.close()


if __name__ == "__main__":
    unittest.main()
