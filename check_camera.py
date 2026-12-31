"""Camera throughput check. Run with RollBench and other camera clients closed."""

import argparse
import time

import numpy as np

from rollbench.session import MODES, camera, driver


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", default=0, type=int)
    ap.add_argument("--mode", choices=list(MODES), default="720p200")
    ap.add_argument("--fmt", choices=["MJPG", "YUY2"], default="MJPG")
    ap.add_argument("--exposure", default="keep")
    args = ap.parse_args()
    cap = camera(vars(args))
    print("Requested", MODES[args.mode], args.fmt, "|", driver(cap))
    ts = []
    repeats = 0
    last = None
    try:
        start = time.perf_counter()
        while time.perf_counter() - start < 7:
            ok, im = cap.read()
            now = time.perf_counter()
            if not ok:
                raise SystemExit(
                    "No frame returned. Try --mode default or another --index."
                )
            if now - start < 1:
                continue
            ts.append(now)
            sample = im[::20, ::20].copy()
            if last is not None and np.array_equal(sample, last):
                repeats += 1
            last = sample
    finally:
        cap.release()
    if len(ts) < 3:
        raise SystemExit("Too few frames. Close other clients or change mode.")
    dt = np.diff(ts) * 1000
    print(
        "Actual resolution", im.shape[1::-1], "| received %.2f fps" % (1000 / dt.mean())
    )
    print(
        "Frame interval ms, p50 / p95 / max",
        np.round(np.percentile(dt, [50, 95, 100]), 2),
    )
    print(
        "Exact repeated subsamples",
        repeats,
        "of",
        len(ts),
        "- move a ball continuously for this check.",
    )
    print("These are host arrival times. Verify motion against an independent timer.")


if __name__ == "__main__":
    main()
