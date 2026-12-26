"""Deterministic image fixture for exercising the actual capture pipeline."""

import math

import cv2
import numpy as np

from .vision import MARKS

SIZE = (960, 540)
HEIGHT = 850
DOT_HEIGHT = 25
D = 80
ZERO = 1.4


def uv(x, y, h=0):
    mag = 0.91 / (1 - h / HEIGHT)
    return 480 + (x - 150) * mag, 270 + y * mag


def profile():
    return {
        "size": SIZE,
        "clicks": [uv(*p) for p in MARKS],
        "height": HEIGHT,
        "dot_height": DOT_HEIGHT,
        "baseline": D,
    }


def make_mat():
    img = np.zeros((540, 960, 3), np.uint8)
    for j in range(0, 540, 30):
        img[j : j + 30] = [65, 103 + 3 * ((j // 30) % 2), 36]
    for a, b in [(0, 1), (1, 2), (2, 3), (3, 0)]:
        cv2.line(
            img,
            tuple(map(round, uv(*MARKS[a]))),
            tuple(map(round, uv(*MARKS[b]))),
            (99, 135, 64),
            1,
        )
    for xx in range(-300, 601, 50):
        for yy in [-190, 190]:
            u, v = map(round, uv(xx, yy))
            cv2.line(img, (u, v - 4), (u, v + 4), (121, 149, 82), 1)
    for xx in range(-300, 590, 18):
        cv2.line(
            img,
            tuple(map(round, uv(xx, 0))),
            tuple(map(round, uv(xx + 8, 0))),
            (136, 161, 115),
            2,
        )
    for i, p in enumerate(MARKS):
        u, v = map(round, uv(*p))
        cv2.drawMarker(img, (u, v), (135, 164, 126), cv2.MARKER_CROSS, 19, 2)
        if i < 6:
            cv2.putText(
                img,
                str(i + 1),
                (u - 5, v + (-16 if p[1] < 0 else 25)),
                0,
                0.46,
                (139, 165, 134),
                1,
                cv2.LINE_AA,
            )
    return img


def render(
    mat, t, speed=1.9, hla=1.3, face=0.8, path=0.35, head=True, ball=True, slow=0
):
    """t=0 is first movement. Imposed head kinematics, no contact model."""
    img = mat.copy()
    back = 0.55
    forward = 0.29
    v = speed * 1000 / 1.55
    length = v * 2 * forward / math.pi
    if t <= -forward - back:
        d = -4
    elif t < -forward:
        d = -4 - (length - 4) * 0.5 * (1 + math.cos(math.pi * (t + forward) / back))
    elif t < 0:
        d = length * math.sin(t / forward * math.pi / 2)
    else:
        d = 0.74 * v * 0.19 * (1 - math.exp(-t / 0.19))
    if head:
        x, y = d - 49, d * math.tan(math.radians(path)) + 0.00006 * d**2
        yaw = math.radians(face + ZERO + 0.04 * min(0, d))
        # Body and dots are independent from the white ball component.
        shape = cv2.boxPoints((uv(x, y, DOT_HEIGHT), (42, 110), math.degrees(yaw)))
        cv2.fillConvexPoly(img, np.int32(shape), (32, 40, 35), lineType=cv2.LINE_AA)
        for sign in (-1, 1):
            u, vv = uv(
                x - sign * D / 2 * math.sin(yaw),
                y + sign * D / 2 * math.cos(yaw),
                DOT_HEIGHT,
            )
            cv2.circle(
                img,
                (round(16 * u), round(16 * vv)),
                103,
                (245, 245, 245),
                -1,
                cv2.LINE_AA,
                shift=4,
            )
    if ball:
        angle = math.radians(hla)
        r = max(0, t) * (speed * 1000 - 500 * max(0, t) * slow)
        u, vv = uv(r * math.cos(angle), r * math.sin(angle), 21.335)
        cv2.circle(
            img, (round(u + 2), round(vv + 4)), 21, (39, 65, 22), -1, cv2.LINE_AA
        )
        cv2.circle(
            img,
            (round(u * 16), round(vv * 16)),
            318,
            (250, 250, 250),
            -1,
            cv2.LINE_AA,
            shift=4,
        )
    return img
