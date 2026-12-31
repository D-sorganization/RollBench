"""Cross-component tests using pixels and an isolated substitute for GSPro."""

import socket
import time
import unittest

import numpy as np

from rollbench import demo, gspro, session
from rollbench.vision import Geometry
from validate import summarize


def receive(sock):
    parser = gspro.Stream()
    while True:
        block = sock.recv(2048)
        if not block:
            raise AssertionError("Receiver closed before packet")
        for msg in parser.feed(block):
            return msg


class WholePath(unittest.TestCase):
    def test_armed_frame_to_local_packet(self):
        # No actual camera or GSPro process involved. Use a private ephemeral port.
        with socket.socket() as server:
            server.bind(("127.0.0.1", 0))
            server.settimeout(3)
            server.listen()
            s = session.Session()
            s.gs = gspro.Link(server.getsockname()[1])
            self.addCleanup(s.gs.close)
            s.source = "camera"
            s.settings = {"source": "test fixture"}
            s.configure(demo.profile())
            mat = demo.make_mat()
            for i in range(-143, -95):
                t = i / 100
                s.process(demo.render(mat, t), t)
            s.action({"op": "zero"})
            self.assertLess(abs(s.state()["yaw"]), 0.1)
            s.action({"op": "connect"})
            peer, _ = server.accept()
            with peer:
                peer.settimeout(3)
                self.assertTrue(receive(peer)["ShotDataOptions"]["IsHeartBeat"])
                peer.sendall(b'{"Code":201,"Player":{"Club":"PT"}}')
                for _ in range(50):
                    if s.allowed():
                        break
                    time.sleep(0.01)
                s.action({"op": "auto", "value": True})
                for i in range(-95, 41):
                    t = i / 100
                    s.process(demo.render(mat, t, speed=1.6, hla=-1.14), t)
                req = receive(peer)
                while req["ShotDataOptions"]["IsHeartBeat"]:
                    req = receive(peer)
                self.assertAlmostEqual(
                    req["BallData"]["Speed"], 1.6 / 0.44704, delta=0.01
                )
                self.assertAlmostEqual(req["BallData"]["HLA"], -1.14, delta=0.05)
                peer.sendall(b'{"Code":200}')
                self.assertFalse(s.auto)
                self.assertEqual(len(s.shots), 1)
                self.assertFalse(s.state()["candidate"])
                self.assertEqual(s.gs.number, 1)
                peer.sendall(b'{"Code":201,"Player":{"Club":"DR"}}')
                time.sleep(0.05)
                self.assertFalse(s.allowed())
                with self.assertRaises(ValueError):
                    s.action({"op": "auto", "value": True})
                s.gs.close()

    def test_validation_math(self):
        data = summarize(
            [
                {
                    "known_direction_deg": "1",
                    "known_face_deg": "",
                    "independent_gate_ms": "120",
                    "hla": "1.25",
                    "face": "",
                    "gates_mps": "2.06",
                }
            ]
        )
        self.assertAlmostEqual(data["gate speed (%)"][0], 3)
        self.assertEqual(data["direction (deg)"], [0.25])
        self.assertEqual(data["face (deg)"], [])

    def test_ray_correction(self):
        profile = demo.profile()
        p = np.array(profile["clicks"])
        center = np.array(demo.SIZE) / 2
        d = p - center
        k = -0.083
        undistorted = d.copy()
        for i in range(15):
            d = undistorted * (1 + k * np.sum((d / 480) ** 2, axis=1, keepdims=True))
        profile["clicks"] = center + d
        geom = Geometry(**profile)
        self.assertAlmostEqual(geom.k, k, delta=0.003)
        self.assertLess(geom.check, 1)

    def test_real_time_guard(self):
        shot = {"id": "unique", "source": "camera", "mph": 3, "hla": 1}
        s = session.Session()
        s.source = "camera"
        s.configure(demo.profile())
        s.last_live = shot
        s.origin_time = time.monotonic() - 61
        self.assertIsNone(s.state()["candidate"])
        with self.assertRaises(ValueError):
            s.action({"op": "send", "id": shot["id"]})
