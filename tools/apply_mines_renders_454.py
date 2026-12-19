#!/usr/bin/env python3
"""Illustrative renders for the last cards without an image (catalog 454).

Thirteen cards still had neither an illustration nor a specifications table. For eight of them
there is an open reference photograph of the documented predecessor / related item, which the
card's own text names. The user asked to build a realistic-looking picture from that photo.

Each render is built procedurally from an SDF model (raymarched, 1024×1024, neutral studio
background, soft contact shadow). No pixels of the reference photo are copied into the
illustration; the photo is only a reference for proportions and conditional colour. Captions say
plainly that the image is an illustrative reconstruction, not a photograph or a working drawing,
and that the reference item does not confirm the appearance of the card's designation.

Mapping (card → reference photo → model):
  mine-audit-v26-su-plt-4m / -plt-5 / -plt-6 → museum ПЛТ-2 (ALLMINES.NET, photo DK, 2014)
  ordnance-v27-krab-m-…                       → museum КБ-КРАБ (ALLMINES.NET, photo DK, 2014)
  ordnance-v27-udm-3-…                        → museum УДМ-Э (ALLMINES.NET, photo DK, 2014)
  mine-audit-v25-yu-pmb-1                     → ПМА-1А photo (ima-usa.com) already in the catalog
  mine-audit-v25-yu-pmb-2                     → ПМА-2 photo (Wikimedia Commons, public domain)
  mine-audit-v25-yu-pmb-3                     → ПМА-3 photo (Wikimedia Commons, US Army, PD)

The other five cards of the thirteen (COBRA, МНП and the three class overviews of sensors) have no
reference photo at all in the open sources, so no illustration is invented for them.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, write_short_report

ROOT = Path(__file__).resolve().parents[1]
VERSION = 454
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-19'
WORK = ROOT / 'build/catalog454-renders'
SIZE = 1024


# ---------- SDF helpers ----------

def sd_sphere(p, c, r):
    return np.linalg.norm(p - c, axis=1) - r


def sd_box(p, c, h):
    q = np.abs(p - c) - h
    return np.linalg.norm(np.maximum(q, 0.0), axis=1) + np.minimum(np.max(q, axis=1), 0.0)


def sd_round_box(p, c, h, r):
    q = np.abs(p - c) - (h - r)
    return np.linalg.norm(np.maximum(q, 0.0), axis=1) + np.minimum(np.max(q, axis=1), 0.0) - r


def sd_cylinder_x(p, c, r, half):
    q = p - c
    d_rad = np.sqrt(q[:, 1] ** 2 + q[:, 2] ** 2) - r
    d_ax = np.abs(q[:, 0]) - half
    return np.minimum(np.maximum(d_rad, d_ax), 0.0) + np.sqrt(
        np.maximum(d_rad, 0.0) ** 2 + np.maximum(d_ax, 0.0) ** 2)


def sd_cylinder_y(p, c, r, half):
    q = p - c
    d_rad = np.sqrt(q[:, 0] ** 2 + q[:, 2] ** 2) - r
    d_ax = np.abs(q[:, 1]) - half
    return np.minimum(np.maximum(d_rad, d_ax), 0.0) + np.sqrt(
        np.maximum(d_rad, 0.0) ** 2 + np.maximum(d_ax, 0.0) ** 2)


def polygon_sd(q, poly):
    """Signed distance to a closed polygon in 2D; q: (N,2); poly: list[(x, y)]."""
    n = len(poly)
    d2 = np.full(len(q), np.inf)
    inside = np.zeros(len(q), dtype=bool)
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        ex, ey = bx - ax, by - ay
        wx, wy = q[:, 0] - ax, q[:, 1] - ay
        t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey + 1e-12), 0.0, 1.0)
        dx = wx - ex * t
        dy = wy - ey * t
        d2 = np.minimum(d2, dx * dx + dy * dy)
        cond = ((ay > q[:, 1]) != (by > q[:, 1])) & (
            q[:, 0] < (bx - ax) * (q[:, 1] - ay) / (by - ay + 1e-12) + ax)
        inside ^= cond
    return np.where(inside, -np.sqrt(d2), np.sqrt(d2))


def sd_lathe_x(p, poly):
    r = np.sqrt(p[:, 1] ** 2 + p[:, 2] ** 2)
    return polygon_sd(np.stack([p[:, 0], r], axis=1), poly)


class Model:
    def __init__(self, sdf, paint, center, radius):
        self.sdf = sdf
        self.paint = paint
        self.center = np.array(center, dtype=float)
        self.radius = radius


# ---------- models (conditional proportions / colours from the open reference photo) ----------

def make_plt2():
    """ПЛТ-2 museum specimen: long dark hull, rounded nose with white/red paint sectors."""
    poly = [
        (0.00, 0.000), (0.00, 0.335), (0.05, 0.335), (0.07, 0.300),
        (1.45, 0.300), (1.52, 0.295), (1.60, 0.268), (1.68, 0.212),
        (1.74, 0.130), (1.76, 0.060), (1.76, 0.000),
    ]

    def sdf(p):
        d = sd_lathe_x(p, poly)
        for x in (0.55, 1.05):
            d = np.minimum(d, sd_cylinder_y(p, np.array([x, 0.32, 0.0]), 0.035, 0.05))
        return d

    def paint(p):
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        r = np.sqrt(y * y + z * z)
        col = np.zeros((len(p), 3), dtype=float)
        base = np.array([0.155, 0.158, 0.170])
        white = np.array([0.80, 0.79, 0.75])
        red = np.array([0.60, 0.17, 0.15])
        col[:] = base
        nose = x > 1.52
        ath = np.abs(np.degrees(np.arctan2(z, y)))
        col[nose & (ath < 62)] = white
        col[nose & (ath >= 62) & (ath < 118)] = red
        col[(x > 1.66) & (r < 0.115)] = np.array([0.02, 0.02, 0.03])
        col[(x > 1.55) & (r >= 0.115) & (r < 0.135)] = base * 0.45
        col[np.abs(x - 1.45) < 0.012] = base * 0.55
        return col

    return Model(sdf, paint, center=(0.88, 0.0, 0.0), radius=1.15)


def make_krab():
    """КБ-КРАБ museum specimen: red-and-white bulbous nose + dark cylindrical body."""
    R = 0.62

    def sdf(p):
        d = sd_sphere(p, np.array([R, 0.0, 0.0]), R)
        d = np.minimum(d, sd_cylinder_x(p, np.array([0.91 + 0.55, 0.0, 0.0]), 0.55, 0.56))
        d = np.minimum(d, sd_sphere(p, np.array([2.02, 0.0, 0.0]), 0.31))
        d = np.minimum(d, sd_cylinder_x(p, np.array([-0.02, 0.0, 0.0]), 0.10, 0.06))
        return d

    def paint(p):
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        col = np.zeros((len(p), 3), dtype=float)
        black = np.array([0.20, 0.20, 0.22])
        white = np.array([0.82, 0.81, 0.77])
        red = np.array([0.62, 0.15, 0.13])
        col[:] = black
        phi = (np.degrees(np.arctan2(z, y)) + 180.0) % 360.0
        wedge = (phi // 45.0).astype(int) % 2
        sphere = x < 0.91
        col[sphere & (wedge == 0)] = white
        col[sphere & (wedge == 1)] = red
        col[x < 0.06] = np.array([0.03, 0.03, 0.04])
        col[np.abs(x - 0.91) < 0.012] = black * 0.5
        return col

    return Model(sdf, paint, center=(1.0, 0.0, 0.0), radius=1.45)


def make_udme():
    """УДМ-Э museum specimen: long olive cylinder, bolted front flange, rounded tail."""
    poly = [
        (0.00, 0.000), (0.00, 0.44), (0.10, 0.44), (0.11, 0.40),
        (2.90, 0.40), (3.05, 0.40), (3.16, 0.37), (3.28, 0.30),
        (3.37, 0.20), (3.42, 0.10), (3.43, 0.000),
    ]

    def sdf(p):
        d = sd_lathe_x(p, poly)
        for x in (0.85, 1.75):
            d = np.minimum(d, sd_cylinder_y(p, np.array([x, 0.43, 0.0]), 0.045, 0.05))
        return d

    def paint(p):
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        col = np.zeros((len(p), 3), dtype=float)
        olive = np.array([0.33, 0.44, 0.22])
        dark = np.array([0.16, 0.20, 0.11])
        col[:] = olive
        fl = x < 0.10
        col[fl] = dark
        ang = np.degrees(np.arctan2(z, y))
        col[fl & (np.abs(np.sin(ang * 0.35)) > 0.80)] = olive * 0.55
        for s in (0.11, 1.30, 2.35, 2.90):
            col[np.abs(x - s) < 0.012] = olive * 0.55
        return col

    return Model(sdf, paint, center=(1.7, 0.0, 0.0), radius=1.9)


def make_pma1a():
    """ПМА-1А: bakelite slab 246×165×76 mm with four longitudinal ribs on top."""
    hy, hz = 0.38, 0.825

    def sdf(p):
        d = sd_round_box(p, np.array([0.0, hy, 0.0]), np.array([1.23, hy, hz]), 0.06)
        for zc in (-0.55, -0.18, 0.18, 0.55):
            d = np.minimum(d, sd_round_box(
                p, np.array([0.0, 2 * hy + 0.02, zc]), np.array([0.92, 0.045, 0.055]), 0.03))
        return d

    def paint(p):
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        col = np.zeros((len(p), 3), dtype=float)
        body = np.array([0.13, 0.13, 0.145])
        col[:] = body
        for sx in (-0.95, 0.95):
            for sz in (-0.68, 0.68):
                m = (y > 2 * hy - 0.02) & (((x - sx) ** 2 + (z - sz) ** 2) < 0.05 ** 2)
                col[m] = body * 1.7
        col[y < 0.10] = body * 0.8
        return col

    return Model(sdf, paint, center=(0.0, 0.45, 0.0), radius=1.75)


def make_pma2():
    """ПМА-2: round plastic mine, 68 mm diameter, 61 mm high, six-spoke fuze handle."""
    def sdf(p):
        d = sd_cylinder_y(p, np.array([0.0, 0.15, 0.0]), 0.34, 0.15)
        d = np.minimum(d, sd_cylinder_y(p, np.array([0.0, 0.31, 0.0]), 0.155, 0.02))
        r = np.sqrt(p[:, 0] ** 2 + p[:, 2] ** 2)
        cone = np.maximum(np.abs(p[:, 1] - 0.36) - 0.05,
                          r - (0.15 - (p[:, 1] - 0.31) * 0.6))
        d = np.minimum(d, cone)
        for a in (0, 60, 120):
            ar = np.radians(a)
            ca, sa = np.cos(ar), np.sin(ar)
            q = p.copy()
            q[:, 0] = p[:, 0] * ca + p[:, 2] * sa
            q[:, 2] = -p[:, 0] * sa + p[:, 2] * ca
            d = np.minimum(d, sd_box(q, np.array([0.0, 0.42, 0.0]),
                                     np.array([0.17, 0.014, 0.028])))
        return d

    def paint(p):
        y = p[:, 1]
        r = np.sqrt(p[:, 0] ** 2 + p[:, 2] ** 2)
        col = np.zeros((len(p), 3), dtype=float)
        body = np.array([0.47, 0.55, 0.34])
        dark = np.array([0.12, 0.12, 0.13])
        col[:] = body
        col[(y > 0.29) & (y <= 0.405) & (r < 0.165)] = dark
        return col

    return Model(sdf, paint, center=(0.0, 0.25, 0.0), radius=0.75)


def make_pma3():
    """ПМА-3: round plastic mine, 111 mm diameter, 40 mm high, black rubber band at the base."""
    def sdf(p):
        d = sd_cylinder_y(p, np.array([0.0, 0.10, 0.0]), 0.555, 0.10)
        d = np.minimum(d, sd_cylinder_y(p, np.array([0.0, 0.215, 0.0]), 0.11, 0.025))
        for a in (0, 90, 180, 270):
            ar = np.radians(a)
            q = p.copy()
            q[:, 0] = p[:, 0] * np.cos(ar) - p[:, 2] * np.sin(ar)
            q[:, 2] = p[:, 0] * np.sin(ar) + p[:, 2] * np.cos(ar)
            d = np.minimum(d, sd_cylinder_y(q, np.array([0.12, 0.215, 0.0]), 0.035, 0.025))
        return d

    def paint(p):
        y = p[:, 1]
        r = np.sqrt(p[:, 0] ** 2 + p[:, 2] ** 2)
        col = np.zeros((len(p), 3), dtype=float)
        body = np.array([0.56, 0.54, 0.36])
        col[:] = body
        col[y < 0.03] = np.array([0.07, 0.07, 0.07])
        col[(y > 0.10) & (r < 0.115)] = body * 0.7
        return col

    return Model(sdf, paint, center=(0.0, 0.12, 0.0), radius=0.70)


# ---------- renderer ----------

def look_at(eye, target, up=(0, 1, 0)):
    eye = np.array(eye, dtype=float)
    target = np.array(target, dtype=float)
    f = target - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, np.array(up, dtype=float))
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return eye, f, r, u


def render(model, W=SIZE, H=SIZE, eye=(2.4, 1.1, 4.2), target=(0.0, 0.25, 0.0), fov=26.0):
    eye, f, r, u = look_at(eye, target)
    xs = (np.arange(W) + 0.5) / W * 2 - 1
    ys = 1 - (np.arange(H) + 0.5) / H * 2
    X, Y = np.meshgrid(xs, ys)
    th = np.tan(np.radians(fov) / 2)
    dirs = (f[None, :] + (X.reshape(-1, 1) * th) * r[None, :]
            + (Y.reshape(-1, 1) * th) * u[None, :])
    dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
    ro = np.tile(eye, (W * H, 1))

    oc = ro - model.center
    b = np.sum(oc * dirs, axis=1)
    c = np.sum(oc * oc, axis=1) - model.radius ** 2
    disc = b * b - c
    t = np.where(disc > 0, np.maximum(-b - np.sqrt(np.maximum(disc, 0)), 0.0), 1e9)
    tmax = np.where(disc > 0, -b + np.sqrt(np.maximum(disc, 0)), 0.0)
    hit = np.zeros(W * H, dtype=bool)
    t_hit = np.zeros(W * H)
    eps = 2e-4
    idx = np.where(disc > 0)[0]
    for _ in range(160):
        if len(idx) == 0:
            break
        p = ro[idx] + dirs[idx] * t[idx, None]
        d = model.sdf(p)
        h = d < eps
        if h.any():
            hit[idx[h]] = True
            t_hit[idx[h]] = t[idx[h]]
        t[idx] = t[idx] + np.maximum(d, eps) * 0.97
        idx = idx[~(h | (t[idx] > tmax[idx]))]

    yy = np.linspace(0, 1, H)[:, None] * np.ones((1, W))
    bg = 246 + (222 - 246) * yy
    img = np.stack([bg, bg, bg * 0.995], axis=2).reshape(-1, 3) / 255.0

    # мягкая контактная тень по маске силуэта
    mask = (hit.reshape(H, W).astype(np.uint8)) * 255
    m = Image.fromarray(mask)
    m2 = Image.new('L', (W, H), 0)
    m2.paste(m, (0, int(H * 0.035)))
    from PIL import ImageFilter
    m2 = m2.filter(ImageFilter.GaussianBlur(W * 0.018))
    sh = np.asarray(m2).reshape(-1, 1) / 255.0
    img = img * (1 - 0.42 * sh)

    idx = np.where(hit)[0]
    if len(idx):
        p = ro[idx] + dirs[idx] * t_hit[idx, None]
        h = 1e-3
        n = np.zeros((len(idx), 3))
        for k in range(3):
            dp = np.zeros(3)
            dp[k] = h
            n[:, k] = (model.sdf(p + dp) - model.sdf(p - dp)) / (2 * h)
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        base = model.paint(p)
        L = np.array([-0.55, 0.80, 0.70])
        L /= np.linalg.norm(L)
        diff = np.clip(n @ L, 0, 1)
        V = -dirs[idx]
        Hh = L[None, :] + V
        Hh /= np.linalg.norm(Hh, axis=1, keepdims=True)
        spec = np.clip(np.sum(n * Hh, axis=1), 0, 1) ** 40
        ao = np.clip(model.sdf(p + n * 0.04) / 0.04, 0, 1)
        shade = 0.30 + 0.62 * diff * (0.65 + 0.35 * ao)
        col = base * shade[:, None] + 0.35 * spec[:, None] * (0.6 + 0.4 * base)
        img[idx] = np.clip(col, 0, 1)

    out = (np.clip(img, 0, 1).reshape(H, W, 3) * 255).astype(np.uint8)
    return Image.fromarray(np.ascontiguousarray(out))


TARGETS = [
    # card id, image id, model, camera
    ('mine-audit-v26-su-plt-4m', 'reconstruction-v454-plt-4m', make_plt2,
     dict(eye=(1.9, 1.15, 4.0), target=(0.88, 0.0, 0.0), fov=30)),
    ('mine-audit-v26-su-plt-5', 'reconstruction-v454-plt-5', make_plt2,
     dict(eye=(3.1, 0.45, 3.9), target=(0.95, 0.0, 0.0), fov=30)),
    ('mine-audit-v26-su-plt-6', 'reconstruction-v454-plt-6', make_plt2,
     dict(eye=(4.6, 0.35, 1.3), target=(0.88, 0.0, 0.0), fov=30)),
    ('ordnance-v27-krab-m-oboznachenie-ne-podtverzhdeno', 'reconstruction-v454-krab-m', make_krab,
     dict(eye=(1.1, 1.1, 4.1), target=(0.95, 0.0, 0.0), fov=30)),
    ('ordnance-v27-udm-3-oboznachenie-ne-podtverzhdeno', 'reconstruction-v454-udm-3', make_udme,
     dict(eye=(2.6, 1.8, 7.6), target=(1.7, 0.0, 0.0), fov=30)),
    ('mine-audit-v25-yu-pmb-1', 'reconstruction-v454-pmb-1', make_pma1a,
     dict(eye=(2.8, 3.0, 4.4), target=(0.0, 0.35, 0.0), fov=30)),
    ('mine-audit-v25-yu-pmb-2', 'reconstruction-v454-pmb-2', make_pma2,
     dict(eye=(1.0, 1.2, 2.0), target=(0.0, 0.22, 0.0), fov=30)),
    ('mine-audit-v25-yu-pmb-3', 'reconstruction-v454-pmb-3', make_pma3,
     dict(eye=(1.0, 1.0, 1.8), target=(0.0, 0.12, 0.0), fov=30)),
]


def caption(card, image_id):
    title = card['title']
    if 'plt' in image_id:
        return (f"{title} — иллюстративная реконструкция внешнего вида по музейной фотографии "
                "ПЛТ-2 (архив ALLMINES.NET, фото DK, 2014). Не фотография и не рабочий чертёж; "
                "цвет и деталировка условны. Музейная ПЛТ-2 — более ранняя конструкция линии "
                "ПЛТ и не подтверждает внешний вид этого проекта.")
    if 'krab' in image_id:
        return (f"{title} — условная иллюстративная реконструкция по музейной фотографии "
                "КБ-КРАБ (архив ALLMINES.NET, фото DK, 2014). Не фотография и не рабочий чертёж; "
                "цвет и деталировка условны. КБ-КРАБ — отдельная, более ранняя мина; снимок "
                "не подтверждает внешний вид КРАБ-М.")
    if 'udm' in image_id:
        return (f"{title} — условная иллюстративная реконструкция по музейной фотографии "
                "УДМ-Э (архив ALLMINES.NET, фото DK, 2014). Не фотография и не рабочий чертёж; "
                "цвет и деталировка условны. Фотография УДМ-Э не описывает индекс УДМ-3.")
    if 'pmb-1' in image_id:
        ref = 'ПМА-1А'
    elif 'pmb-2' in image_id:
        ref = 'ПМА-2'
    else:
        ref = 'ПМА-3'
    return (f"{title} — условная иллюстративная реконструкция внешнего вида по открытой "
            f"фотографии {ref}. Не фотография и не рабочий чертёж; цвет и деталировка условны. "
            f"Связь обозначения PMB с {ref} не доказана, снимок не подтверждает внешний вид "
            "этой записи.")


def source_record(card, image_id):
    if 'plt' in image_id:
        url = 'https://allmines.net/catalog/russia/mines/plt2/'
        ref = 'музейного фото ПЛТ-2 (архив ALLMINES.NET, фото DK, 2014)'
    elif 'krab' in image_id:
        url = 'https://allmines.net/catalog/russia/mines/crab/'
        ref = 'музейного фото КБ-КРАБ (архив ALLMINES.NET, фото DK, 2014)'
    elif 'udm' in image_id:
        url = 'https://allmines.net/catalog/russia/mines/udme/'
        ref = 'музейного фото УДМ-Э (архив ALLMINES.NET, фото DK, 2014)'
    elif 'pmb-1' in image_id:
        url = ('https://www.ima-usa.com/products/original-yugoslavian-cold-war-training-'
               'pma-1a-anti-personnel-blast-mine-inert')
        ref = 'фотографии ПМА-1А (ima-usa.com), уже хранимой в карточке eng-pma-1a'
    elif 'pmb-2' in image_id:
        url = 'https://commons.wikimedia.org/wiki/File:PMA-2_(Mine).jpg'
        ref = 'фотографии ПМА-2 (Wikimedia Commons, public domain), уже хранимой в карточке eng-pma-2'
    else:
        url = 'https://en.wikipedia.org/wiki/File:PMA-3_landmine.JPEG'
        ref = 'фотографии ПМА-3 (Wikimedia Commons, US Army, public domain), уже хранимой в карточке eng-pma-3'
    return {
        'id': f'source-{image_id}',
        'title': f'{card["title"]} — иллюстративная реконструкция по {ref}; '
                 'исходное фото в каталог не копировалось',
        'url': url,
        'accessedAt': TODAY,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    WORK.mkdir(parents=True, exist_ok=True)
    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {c['id']: c for c in data['cards']}

    rendered = []
    for card_id, image_id, maker, cam in TARGETS:
        card = cards[card_id]
        if card['images']:
            raise RuntimeError(f'{card_id}: у карточки уже есть изображение')
        img = render(maker(), **cam)
        out = WORK / (image_id + '.png')
        img.save(out)
        rendered.append((card, image_id, out))
        print('рендер:', image_id)
    print('всего рендеров:', len(rendered))

    if not args.apply:
        print(NL + 'сухой прогон: PNG в build/catalog454-renders, каталог не изменён')
        return 0

    for card, image_id, out in rendered:
        raster = Image.open(out).convert('RGB')
        raster.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        full_rel = f'images/{image_id}.webp'
        thumb_rel = f'thumbs/{image_id}.webp'
        raster.save(ASSETS / full_rel, 'WEBP', quality=88, method=6)
        miniature = raster.copy()
        miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
        miniature.save(ASSETS / thumb_rel, 'WEBP', quality=84, method=6)
        card['images'] = [{
            'id': image_id,
            'localPath': full_rel,
            'caption': caption(card, image_id),
            'width': raster.width,
            'height': raster.height,
            'position': 0,
            'thumbnailPath': thumb_rel,
        }]
        card['sources'] = [s for s in card['sources'] if s['id'] != f'source-{image_id}']
        card['sources'].append(source_record(card, image_id))
        card['verifiedAt'] = TODAY

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'updated': len(rendered), 'catalogVersion': VERSION, 'cards': len(data['cards']),
              'images': sum(len(c['images']) for c in data['cards']),
              'shortArticlesLeft': len(short)}
    if sqlite3.sqlite_version_info > SQLITE_PIN:
        result['database'] = (f'skipped: SQLite {sqlite3.sqlite_version} is newer than the '
                              '3.45.1 pin; run tools/build_database_wsl.sh')
        print(result['database'], file=sys.stderr)
    else:
        result['build'] = build(PRODUCTION_CATALOG, PRODUCTION_DATABASE)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
