"""Shot acquisition, rejection and planar stroke metrics. SI time, mm, degrees."""

import math
import statistics as st
from collections import deque

import numpy as np


def slope(x, y):
    a, b = np.polyfit(x, y, 1)
    return (
        float(a),
        float(b),
        float(np.mean((np.asarray(y) - (a * np.asarray(x) + b)) ** 2) ** 0.5),
    )


def club_metrics(history, t0, zero):
    out = {
        "face": None,
        "path": None,
        "face_path": None,
        "head_mps": None,
        "address": None,
        "back_mm": None,
        "back_ms": None,
        "forward_ms": None,
        "tempo": None,
        "gap_ms": None,
        "club_note": "No reliable marker pair near contact",
    }
    data = np.array([p for p in history if t0 - 2.5 < p[0] <= t0], float)
    if len(data) < 4:
        return out
    t, x, y, angle = data.T
    gap = t0 - t[-1]
    out["gap_ms"] = gap * 1000
    near = t >= t0 - 0.065
    if (
        gap > 0.026
        or near.sum() < 3
        or np.ptp(t[near]) < 0.014
        or max(np.diff(t[near])) > 0.030
    ):
        out["club_note"] = "Too few pre-contact samples"
        return out
    vx, _, rx = slope(t[near] - t0, x[near])
    vy, _, ry = slope(t[near] - t0, y[near])
    if vx < 100 or rx > 3 or ry > 2 or x[-1] > 0 or x[-1] < -160:
        out["club_note"] = "Unstable or missing forward stroke"
        return out
    out.update(
        path=math.degrees(math.atan2(vy, vx)), head_mps=math.hypot(vx, vy) / 1000
    )
    out["club_note"] = (
        "Square the putter and set face zero"
        if zero is None
        else "Pre-contact estimate"
    )
    if zero is not None:
        _, intercept, rms = slope(t[near] - t0, angle[near] - zero)
        if rms <= 1.25 and abs(intercept) <= 23:
            out.update(face=intercept, face_path=intercept - out["path"])
        else:
            out["club_note"] = "Unstable face markers"
    # Last continuous segment only. Find a settled address before the deepest point.
    breaks = np.flatnonzero(np.diff(t) > 0.055)
    i0 = int(breaks[-1] + 1) if len(breaks) else 0
    i = i0 + int(np.argmin(x[i0:]))
    if not (0.07 < t0 - t[i] < 0.8 and i - i0 >= 6):
        return out
    for j in range(i - 1, i0, -1):
        base = (t >= t[j] - 0.15) & (t <= t[j]) & (t >= t[i0])
        if base.sum() < 4 or np.ptp(t[base]) < 0.09 or np.ptp(x[base]) > 3:
            continue
        rest = float(np.median(x[base]))
        if rest - x[i] < 22 or abs(rest - x[-1]) > 55:
            continue
        crossing = np.flatnonzero((t > t[j]) & (t < t[i]) & (x < rest - 4))
        if not len(crossing):
            continue
        begin = t[crossing[0]]
        if t[i] - begin < 0.10:
            continue
        out.update(
            back_mm=rest - x[i],
            back_ms=(t[i] - begin) * 1000,
            forward_ms=(t0 - t[i]) * 1000,
            tempo=(t[i] - begin) / (t0 - t[i]),
        )
        if zero is not None:
            out["address"] = float(np.median(angle[base]) - zero)
        break
    return out


def measure(origin, samples, history, zero):
    if len(samples) < 5:
        raise ValueError(
            "Fewer than five moving frames. Check FPS, exposure and contrast."
        )
    t, x, y = np.asarray(samples, dtype=float).T
    t = t - t[0]
    dx, dy = x - origin[0], y - origin[1]
    if np.ptp(x) < 160 or dx[0] > 145 or np.min(np.diff(x)) <= 0:
        raise ValueError("Short, late or reversing track.")
    if min(np.diff(t)) <= 0 or max(np.diff(t)) > 0.083:
        raise ValueError("Frame timing gap. Reduce resolution or check USB mode.")
    m, b, line_rms = slope(dx, dy)
    angle = math.degrees(math.atan(m))
    if abs(b) > 7 or line_rms > 3 or abs(angle) > 18:
        raise ValueError(
            "Track does not project back to the starting ball on a straight line."
        )
    dist = dx * math.cos(math.radians(angle)) + dy * math.sin(math.radians(angle))
    v, _offset, speed_rms = slope(t, dist)
    if not 250 <= v <= 6500 or speed_rms > max(5, 0.025 * np.ptp(x)):
        raise ValueError(
            "Speed or linear fit outside limits. Check frame timing and exposure."
        )
    # The estimate is the slope over the measured window, not an extrapolated launch speed.
    n = min(len(t), max(4, int(np.sum(t < 0.07))))
    early, intercept, _ = slope(t[:n], dist[:n])
    if early <= 0 or not -0.13 < -intercept / early < 0.010:
        raise ValueError("Ambiguous time of first motion.")
    t0 = samples[0][0] - intercept / early
    result = {
        "mps": v / 1000,
        "mph": v / 447.04,
        "hla": angle,
        "frames": len(t),
        "span_mm": float(np.ptp(x)),
        "line_rms": line_rms,
        "speed_rms": speed_rms,
        "first_mm": float(dx[0]),
        "last_mm": float(dx[-1]),
        "fps": (len(t) - 1) / t[-1],
        "offset_10ft": 120 * m,
        "origin": list(origin),
    }
    # Physical check against two independent transverse gates, at fixed mat
    # coordinates (not relative to the address position). Compare axial speeds.
    result["gates_mps"] = None
    if x[0] <= 80 and x[-1] >= 320:
        ta, tb = np.interp([80, 320], x, t)
        result["gates_mps"] = float(0.240 / (tb - ta))
    result.update(club_metrics(history, t0, zero))
    result["ball"] = [[1000 * (a - t0), x, y] for a, x, y in samples]
    result["club"] = [
        [1000 * (a - t0), x, y, r] for a, x, y, r in history if a >= t0 - 2.5
    ]
    result["zero"] = zero
    return result


class Tracker:
    def __init__(self, zero=None):
        self.zero = zero
        self.history = deque(maxlen=2500)
        self.reset("Place a stationary ball at the start cross")

    def reset(self, note):
        self.phase = "Waiting"
        self.note = note
        self.samples = []
        self.rest = deque(maxlen=600)
        self.origin = None
        self.last = None

    def set_zero(self, t):
        A = [(a, x, y, r) for a, x, y, r in self.history if t - a < 0.38]
        if len(A) < 5 or A[-1][0] - A[0][0] < 0.2 or t - A[-1][0] > 0.05:
            raise ValueError("Hold both dots visible and still for half a second.")
        _, x, y, r = np.array(A).T
        if np.ptp(x) > 3 or np.ptp(y) > 3 or np.ptp(r) > 1.8:
            raise ValueError("Putter moved. Hold the face against the square.")
        self.zero = float(np.median(r))
        return self.zero

    def feed(self, t, balls, head):
        if head is not None:
            self.history.append((t, *head[:3]))
        while self.history and self.history[0][0] < t - 3:
            self.history.popleft()
        if self.phase == "Waiting":
            near = [p[:2] for p in balls if abs(p[0]) <= 30 and abs(p[1]) <= 30]
            if len(near) != 1:
                self.rest.clear()
                return
            p = near[0]
            if self.rest and (
                math.dist(p, self.rest[0][1:]) > 3 or t - self.rest[-1][0] > 0.09
            ):
                self.rest.clear()
            self.rest.append((t, *p))
            if len(self.rest) >= 6 and t - self.rest[0][0] >= 0.35:
                self.origin = tuple(
                    st.median(row[i] for row in self.rest) for i in (1, 2)
                )
                self.phase, self.note, self.last = (
                    "Ready",
                    "Ball locked. Putt toward the target.",
                    t,
                )
            return
        ox, oy = self.origin
        prev = self.samples[-1][1:] if self.samples else self.origin
        options = [
            p[:2]
            for p in balls
            if p[0] >= prev[0] - 4
            and abs(p[1] - oy) < 13 + 0.36 * max(0, p[0] - ox)
            and p[0] - prev[0] < max(15, 7000 * (t - self.last) + 15)
        ]
        if len(options) > 1:
            self.reset("Multiple balls detected. Clear the lane.")
            return
        if options:
            x, y = options[0]
            if self.phase == "Ready" and x - ox < 6:
                self.last = t
                return
            if self.phase == "Ready":
                self.phase, self.note = "Tracking", "Fitting the first 390 mm of roll"
            if x > prev[0] + 0.25:
                self.samples.append((t, x, y))
                self.last = t
        if self.phase == "Ready":
            if t - self.last > 0.11:
                self.reset("Ball lost. Set it back on the cross.")
            return
        if (
            self.samples
            and (self.samples[-1][1] - ox >= 390 or t - self.samples[0][0] > 0.75)
        ) or t - self.last > 0.09:
            return self.finish()

    def finish(self):
        if self.phase != "Tracking":
            return
        try:
            shot = measure(self.origin, self.samples, self.history, self.zero)
        except ValueError as e:
            self.reset("Rejected · " + str(e))
            return
        self.reset("Recorded. Return the ball for the next putt.")
        self.history.clear()
        return shot
