"""Rebuild the portable HTML viewer with synthetic, image-derived example data."""

import base64
import json

from rollbench import demo
from rollbench.session import ROOT, Session


def build():
    examples = [
        (1.55, -0.9, -0.55, -0.45),
        (1.42, 0.33, 0.1, 0.7),
        (1.80, -0.12, -0.32, 0.3),
        (1.49, -0.55, -0.6, -0.8),
        (1.66, 0.24, 0.3, -0.3),
        (1.9, 1.3, 0.8, 0.35),
    ]
    s = Session()
    s.source = "demo"
    s.settings = {"source": "demo"}
    s.info = "Synthetic frames · 120 fps timebase"
    mat = demo.make_mat()
    for v, a, f, p in examples:
        s.configure(demo.profile(), demo.ZERO)
        s.times.clear()
        for i in range(-185, round(49 / v) + 1):
            t = i / 120
            s.process(demo.render(mat, t, speed=v, hla=a, face=f, path=p), t)
    assert len(s.shots) == len(examples)
    snap = {
        "shots": s.shots,
        "state": s.state(),
        "image": "data:image/jpeg;base64," + base64.b64encode(s.preview()).decode(),
    }
    page = (ROOT / "panel.html").read_text(encoding="utf-8")
    page = page.replace(
        "const offline = window.SNAPSHOT || null;",
        "const offline=" + json.dumps(snap, allow_nan=False) + ";",
    )
    (ROOT / "RollBench-Review.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    build()
