"""Monochrome, single overhead camera. All metric coordinates are in mm."""

import itertools
import math

import cv2
import numpy as np

# +x down the line. +y is the player's right when looking toward the target.
MARKS = np.array(
    [
        [-300, -200],
        [600, -200],
        [600, 200],
        [-300, 200],
        [150, -200],
        [150, 200],
        [0, 0],
        [400, 0],
    ],
    float,
)
RADIUS = 21.335


class Geometry:
    """Six alignment marks, two independent checks. Fixed lens and crop only."""

    def __init__(self, size, clicks, height, dot_height=25, baseline=80):
        self.size = tuple(size)
        self.center = np.array(size, float) / 2
        self.scale = max(size) / 2
        self.height, self.dot_height, self.baseline = height, dot_height, baseline
        if not (
            260 <= height <= 3000 and 0 <= dot_height < 100 and 50 <= baseline <= 130
        ):
            raise ValueError(
                "Check lens height, marker height and marker spacing in mm."
            )
        pts = np.array(clicks, float)
        if pts.shape != (8, 2) or not (
            np.isfinite(pts).all() and (pts >= 0).all() and (pts <= size).all()
        ):
            raise ValueError(
                "Select all eight marks on this frame in the numbered order."
            )
        quad = pts[:4].astype("float32")
        if not cv2.isContourConvex(quad) or abs(cv2.contourArea(quad)) < 0.13 * np.prod(
            size
        ):
            raise ValueError("Wrong corner order or the marked rectangle is too small.")
        # A division model absorbs moderate barrel distortion. Do not train on checks 7/8.
        delta = pts - self.center
        r2 = np.sum(delta**2, axis=1, keepdims=True) / self.scale**2

        def fit(k):
            flat = self.center + delta / (1 + k * r2)
            H = cv2.getPerspectiveTransform(
                flat[:4].astype("float32"), MARKS[:4].astype("float32")
            )
            mapped = cv2.perspectiveTransform(flat.reshape(1, -1, 2), H)[0]
            err = np.linalg.norm(mapped - MARKS, axis=1)
            return (max(err[4:6]) + abs(k) * 2, float(k), H, err)

        _, self.k, self.H, err = min(
            (fit(k) for k in np.linspace(-0.32, 0.32, 321)), key=lambda v: v[0]
        )
        self.check = float(max(err[6:]))
        self.edge = float(max(err[4:6]))
        if not np.isfinite(err).all() or self.check > 5 or self.edge > 5:
            raise ValueError(
                f"Recheck marks and lens. Edge error {self.edge:.1f} mm, independent error {self.check:.1f} mm (limit 5)."
            )
        self.axis = self.flat(*self.center)
        self.pxmm = 1 / self.local_scale(*self.center)
        if not 0.34 <= self.pxmm <= 6:
            raise ValueError("Frame the 900 mm board across most of the image.")

    def flat(self, u, v):
        cx, cy = self.center
        d = 1 + self.k * ((u - cx) ** 2 + (v - cy) ** 2) / self.scale**2
        x, y = cx + (u - cx) / d, cy + (v - cy) / d
        a, b, c = self.H
        z = c[0] * x + c[1] * y + c[2]
        return ((a[0] * x + a[1] * y + a[2]) / z, (b[0] * x + b[1] * y + b[2]) / z)

    def local_scale(self, u, v):
        x, y = self.flat(u, v)
        a, b = self.flat(u + 1, v)
        c, d = self.flat(u, v + 1)
        return math.sqrt(abs((a - x) * (d - y) - (b - y) * (c - x)))

    def point(self, u, v, h):
        # Exact for parallel object planes and known camera foot. Approximate the
        # foot using the optical axis intersection, so mount close to vertical.
        x, y = self.flat(u, v)
        return (
            float(x + (self.axis[0] - x) * h / self.height),
            float(y + (self.axis[1] - y) * h / self.height),
        )


class Detector:
    def __init__(self, geometry, threshold=175):
        self.g = geometry
        self.level = int(threshold)
        self.prior = None

    def find(self, frame):
        if frame.shape[:2] != self.g.size[::-1]:
            raise ValueError("Frame size changed. Recalibrate.")
        gray = frame if frame.ndim == 2 else cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        mask = cv2.threshold(gray, self.level, 255, cv2.THRESH_BINARY)[1]
        contours = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]
        balls, dots = [], []
        if len(contours) > 8000:
            return [], None
        # Shape and physical size reject tape lines, shafts and reflections.
        lo = max(5, int(14 * self.g.pxmm**2))
        for contour in contours:
            _left, _top, w, h = cv2.boundingRect(contour)
            if (
                w * h < lo
                or w * h > 8000 * self.g.pxmm**2
                or min(w, h) / max(w, h) < 0.65
            ):
                continue
            moments = cv2.moments(contour)
            area = moments["m00"]
            if area / (w * h) < 0.45:
                continue
            u, v = moments["m10"] / area, moments["m01"] / area
            diam = math.sqrt(4 * area / math.pi) * self.g.local_scale(u, v)
            if 30 < diam * (1 - RADIUS / self.g.height) < 54:
                x, y = self.g.point(u, v, RADIUS)
                if -55 < x < 595 and abs(y) < 185:
                    balls.append((x, y, float(u), float(v)))
            elif 7 < diam * (1 - self.g.dot_height / self.g.height) < 20:
                x, y = self.g.point(u, v, self.g.dot_height)
                if -310 < x < 180 and abs(y) < 155:
                    dots.append((x, y, float(u), float(v)))
        if len(dots) > 24:
            return balls, None
        best = None
        score = math.inf
        for a, b in itertools.combinations(sorted(dots, key=lambda p: p[1]), 2):
            dx, dy = b[0] - a[0], b[1] - a[1]
            spacing = math.hypot(dx, dy)
            yaw = math.degrees(math.atan2(-dx, dy))
            x, y = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            if (
                abs(spacing - self.g.baseline) > 0.11 * self.g.baseline
                or abs(yaw) > 23
                or abs(y) > 95
            ):
                continue
            distance = (
                math.dist(self.prior, (x, y)) if self.prior else math.hypot(x + 50, y)
            )
            cost = abs(spacing - self.g.baseline) + 0.06 * distance + 0.12 * abs(y)
            if cost < score:
                score, best = cost, (x, y, yaw, a[2:], b[2:])
        self.prior = best[:2] if best else None
        return balls, best
