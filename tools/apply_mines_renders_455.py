#!/usr/bin/env python3
"""Re-render the eight batch-454 reconstructions as photorealistic studio renders (catalog 455).

The user asked to make the illustrations as realistic as possible, "like the photo". The same
eight cards keep the same image ids (`reconstruction-v454-*`); only the image files and their
dimensions are replaced in place (as batch 453 redid the 452 grenade renders).

What changed in the renderer compared to batch 454:
* supersampled 1.5x (1536 px -> 1024 px LANCZOS), tone-mapped with a filmic curve and gamma;
* physically-flavoured shading: GGX specular with per-material roughness, metallic parts
  (КБ-КРАБ eye, УДМ-Э tail cap, brass pins of ПМА-2), hemisphere ambient, three-point studio
  lights plus a top softbox, SDF-based ambient occlusion and raymarched soft key-light shadows;
* a real studio floor with soft contact shadow (bilinearly upsampled coarse shadow map);
* procedural micro-relief (bump from value noise) and wear/scratches/chips in albedo;
* photo-accurate geometry: ПЛТ-2 spherical nose with a large round cavity, knobs, sockets and
  hull brackets; КБ-КРАБ diagonal red/white spiral bands, pole socket, lifting eye, seam rivets;
  УДМ-Э stepped nose flange with clamps, seam rings, bare-metal tail cap; ПМА-1А four ribs of two
  lengths, corner plugs, stepped base; ПМА-2 black bakelite fuze boss with six-spoke star and
  brass pins; ПМА-3 raised rim, four-lug boss and the «ПМА-3» embossed + «7501» white stencil.

Nothing is copied from the reference photographs: they stay references for proportions and
conditional colour. Captions are unchanged from batch 454 (illustrative reconstruction, not a
photograph or a working drawing; colour and detail are conditional; the reference item does not
confirm the appearance of this designation).
"""
import argparse
import json
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, write_short_report

ROOT = Path(__file__).resolve().parents[1]
VERSION = 455
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-19'
WORK = ROOT / 'build/catalog455-renders'
SIZE = 1024
SS = 1.5


T = np.random.RandomState(11).rand(32, 32, 32).astype(np.float32)
T2 = np.random.RandomState(23).rand(32, 32, 32).astype(np.float32)


def noise3(q, table=T):
    """Smooth value noise on a 32^3 lattice wrapped."""
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3.0 - 2.0 * f)
    i0x, i0y, i0z = i[:, 0] & 31, i[:, 1] & 31, i[:, 2] & 31
    i1x, i1y, i1z = (i[:, 0] + 1) & 31, (i[:, 1] + 1) & 31, (i[:, 2] + 1) & 31
    fx, fy, fz = f[:, 0], f[:, 1], f[:, 2]
    c00 = table[i0x, i0y, i0z] * (1 - fx) + table[i1x, i0y, i0z] * fx
    c01 = table[i0x, i0y, i1z] * (1 - fx) + table[i1x, i0y, i1z] * fx
    c10 = table[i0x, i1y, i0z] * (1 - fx) + table[i1x, i1y, i0z] * fx
    c11 = table[i0x, i1y, i1z] * (1 - fx) + table[i1x, i1y, i1z] * fx
    c0 = c00 * (1 - fy) + c10 * fy
    c1 = c01 * (1 - fy) + c11 * fy
    return c0 * (1 - fz) + c1 * fz


def fbm(q, octaves=3, table=T):
    v = noise3(q, table)
    a = 0.5
    tot = 1.0
    for k in range(1, octaves):
        v = v + a * noise3(q * (2 ** k) * 1.03 + 7.3 * k, table)
        tot += a
        a *= 0.5
    return v / tot


# ---------- SDF ----------

def sd_sphere(p, c, r):
    return np.linalg.norm(p - c, axis=1) - r


def sd_box(p, c, h):
    q = np.abs(p - c) - h
    return np.linalg.norm(np.maximum(q, 0.0), axis=1) + np.minimum(np.max(q, axis=1), 0.0)


def sd_round_box(p, c, h, r):
    q = np.abs(p - c) - (h - r)
    return np.linalg.norm(np.maximum(q, 0.0), axis=1) + np.minimum(np.max(q, axis=1), 0.0) - r


def sd_cyl(p, c, r, half, axis=0):
    q = p - c
    o = [0, 1, 2]
    o.remove(axis)
    a, b = o
    d_rad = np.sqrt(q[:, a] ** 2 + q[:, b] ** 2) - r
    d_ax = np.abs(q[:, axis]) - half
    return np.minimum(np.maximum(d_rad, d_ax), 0.0) + np.sqrt(
        np.maximum(d_rad, 0.0) ** 2 + np.maximum(d_ax, 0.0) ** 2)


def sd_torus(p, c, R, r, axis=1):
    """Torus around `axis`."""
    q = p - c
    o = [0, 1, 2]
    o.remove(axis)
    a, b = o
    radial = np.sqrt(q[:, a] ** 2 + q[:, b] ** 2) - R
    return np.sqrt(radial ** 2 + q[:, axis] ** 2) - r


def polygon_sd(q, poly):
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
    d = polygon_sd(np.stack([p[:, 0], r], axis=1), poly)
    return d


class Model:
    def __init__(self, sdf, paint, mat, bump, center, radius, floor_y=-0.30):
        self.sdf = sdf
        self.paint = paint      # p -> (N,3) base colour
        self.mat = mat          # p, n -> (alb, rough, metal)
        self.bump = bump        # p -> scalar height field
        self.center = np.array(center, dtype=float)
        self.radius = radius
        self.floor_y = floor_y


# ---------- textures ----------

def text_mask(lines, size, W=512):
    """Render text lines to float mask [0..1]."""
    img = Image.new('L', (W, W), 0)
    d = ImageDraw.Draw(img)
    y = 30
    for text, fontsize in lines:
        for path in ('C:/Windows/Fonts/arialbd.ttf', 'C:/Windows/Fonts/arial.ttf'):
            try:
                font = ImageFont.truetype(path, fontsize)
                break
            except Exception:
                font = ImageFont.load_default()
        bbox = d.textbbox((0, 0), text, font=font)
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
        d.text(((W - w) / 2 - bbox[0], y - bbox[1]), text, font=font, fill=255)
        y += h + 24
    return np.asarray(img, dtype=np.float32) / 255.0


def sample_tex(tex, u, v):
    """Nearest sample of a 2D float array; u, v in [0,1]."""
    H, W = tex.shape
    iu = np.clip((u * (W - 1)).astype(int), 0, W - 1)
    iv = np.clip((v * (H - 1)).astype(int), 0, H - 1)
    return tex[iv, iu]


# ---------- models ----------

def grain_alb(alb, p, large_amp=0.03, fine_amp=0.035):
    large = fbm(p * 2.0, 2)
    fine = fbm(p * 24.0, 2)
    f = 1.0 - 0.5 * large_amp + large_amp * large + fine_amp * (fine - 0.5)
    return alb * f[:, None]


def paint_plt2(p):
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    r = np.sqrt(y * y + z * z)
    ath = np.abs(np.degrees(np.arctan2(z, y)))
    black = np.array([0.105, 0.108, 0.115])
    white = np.array([0.80, 0.79, 0.74])
    red = np.array([0.62, 0.155, 0.135])
    col = np.tile(black, (len(p), 1))
    nose = x > 1.49
    dome = nose & (r > 0.203)
    col[dome & (ath < 40)] = white
    col[dome & (ath >= 40) & (ath < 58)] = black
    col[dome & (ath >= 58) & (ath < 122)] = red
    col[dome & (ath >= 122) & (ath < 140)] = black
    col[dome & (ath >= 140)] = white
    # выступающие грибки и гнёзда — чёрные
    col[nose & (r > 0.305)] = black
    return col


def make_plt2():
    hull_poly = [
        (0.00, 0.000), (0.00, 0.335), (0.045, 0.335), (0.055, 0.300),
        (1.50, 0.300), (1.52, 0.300), (1.52, 0.000),
    ]
    def sdf(p):
        d = sd_lathe_x(p, hull_poly)
        # сферический нос-купол с центром на стыке
        d = np.minimum(d, sd_sphere(p, np.array([1.52, 0.0, 0.0]), 0.300))
        # большая круглая полость в носе (вычитаем цилиндр по оси X)
        d = np.maximum(d, -sd_cyl(p, np.array([1.68, 0.0, 0.0]), 0.200, 0.22, axis=0))
        # два грибка-кноба: верхний левый и правый боковой
        for az, el, stem, cap_r in ((148, 26, 0.050, 0.085), (-30, 2, 0.045, 0.075), (-118, -22, 0.035, 0.062)):
            a, b = np.radians(az), np.radians(el)
            base = np.array([1.60 + 0.20 * np.cos(b) * np.cos(a),
                             0.27 * np.sin(b),
                             -0.27 * np.cos(b) * np.sin(a)])
            nrm = base - np.array([1.52, 0.0, 0.0])
            nrm /= np.linalg.norm(nrm)
            q = p - base
            along = q @ nrm
            rd = np.sqrt(np.maximum((q ** 2).sum(axis=1) - along ** 2, 0))
            stem_d = np.maximum(rd - 0.032, np.abs(along - stem * 0.5) - stem * 0.5)
            cap_d = np.maximum(rd - cap_r, np.abs(along - stem - 0.018) - 0.022)
            d = np.minimum(d, np.minimum(stem_d, cap_d))
        # два тёмных круглых гнезда
        for az, el in ((-72, 30), (72, -30)):
            a, b = np.radians(az), np.radians(el)
            base = np.array([1.58 + 0.17 * np.cos(b) * np.cos(a),
                             0.24 * np.sin(b),
                             -0.24 * np.cos(b) * np.sin(a)])
            nrm = base - np.array([1.52, 0.0, 0.0])
            nrm /= np.linalg.norm(nrm)
            q = p - base
            along = q @ nrm
            rd = np.sqrt(np.maximum((q ** 2).sum(axis=1) - along ** 2, 0))
            cup = np.maximum(rd - 0.078, np.abs(along - 0.012) - 0.024)
            hole = np.maximum(rd - 0.052, np.abs(along + 0.03) - 0.035)
            d = np.minimum(d, cup)
            d = np.maximum(d, -hole)
        # верхние кронштейны (две пары пластин)
        for x in (0.50, 1.02):
            for z in (-0.062, 0.062):
                d = np.minimum(d, sd_round_box(
                    p, np.array([x, 0.325, z]), np.array([0.055, 0.042, 0.012]), 0.008))
        return d

    def mat(p, n):
        alb = paint_plt2(p)
        x = p[:, 0]
        r = np.sqrt(p[:, 1] ** 2 + p[:, 2] ** 2)
        d = fbm(p * 2.2, 3)
        alb = grain_alb(alb, p, 0.07, 0.06)
        wear = np.clip((fbm(p * 30.0, 2) - 0.66) * 8.0, 0, 1)
        alb = alb * (1 - 0.07 * wear[:, None])
        inside = (x > 1.50) & (r < 0.202)
        alb[inside] = alb[inside] * 0.22 + 0.006
        sphere_r = np.sqrt((x - 1.52) ** 2 + r ** 2)
        knobs = (x > 1.45) & (x < 1.98) & ~inside & (np.abs(sphere_r - 0.300) > 0.008)
        alb[knobs] = np.array([0.10, 0.10, 0.11])
        rough = np.full(len(p), 0.30) + 0.10 * (d - 0.5) + 0.10 * wear
        rough[inside] = 0.85
        rough[knobs] = 0.24
        metal = np.zeros(len(p))
        return alb, np.clip(rough, 0.12, 0.95), metal

    def bump(p):
        return 0.55 * fbm(p * 7.0, 2) + 0.35 * fbm(p * 22.0, 2)

    return Model(sdf, paint_plt2, mat, bump, center=(0.88, 0.0, 0.0), radius=1.25, floor_y=-0.339)


def paint_krab(p):
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    r = np.sqrt(y * y + z * z)
    black = np.array([0.175, 0.18, 0.19])
    white = np.array([0.84, 0.83, 0.79])
    red = np.array([0.63, 0.15, 0.13])
    col = np.tile(black, (len(p), 1))
    sphere = (x < 1.06) & (r > 0.012)
    phi = np.arctan2(z, y) / (2 * np.pi)
    theta = np.arccos(np.clip((x - 0.62) / 0.62, -1, 1)) / np.pi
    s_ = (phi * 3.0 + 0.95 * theta) % 1.0
    col[sphere & (s_ < 0.5)] = red
    col[sphere & (s_ >= 0.5)] = white
    col[(x < 0.07) & (r < 0.115)] = black * 0.35
    return col


def make_krab():
    R = 0.62

    def sdf(p):
        d = sd_sphere(p, np.array([R, 0.0, 0.0]), R)
        d = np.minimum(d, sd_cyl(p, np.array([1.50, 0.0, 0.0]), 0.55, 0.55, axis=0))
        d = np.minimum(d, sd_sphere(p, np.array([2.02, 0.0, 0.0]), 0.31))
        # полюсной патрубок с раструбом
        d = np.minimum(d, sd_cyl(p, np.array([-0.03, 0.0, 0.0]), 0.095, 0.055, axis=0))
        d = np.minimum(d, sd_cyl(p, np.array([-0.075, 0.0, 0.0]), 0.062, 0.03, axis=0))
        d = np.maximum(d, -sd_cyl(p, np.array([-0.10, 0.0, 0.0]), 0.042, 0.06, axis=0))
        # два круглых прилива-крышки
        for px, py, pz in ((0.55, 0.45, 0.36), (0.42, -0.30, 0.50)):
            c = np.array([px, py, pz])
            c = c / np.linalg.norm(c) * (R - 0.008)
            d = np.minimum(d, sd_cyl(p, c, 0.062, 0.020, axis=1))
        # рым-скоба сверху: горизонтальное кольцо на стойке
        d = np.minimum(d, sd_cyl(p, np.array([0.62, R + 0.03, 0.0]), 0.022, 0.03, axis=1))
        d = np.minimum(d, sd_torus(p, np.array([0.62, R + 0.10, 0.0]), 0.055, 0.013, axis=1))
        # шов на цилиндре
        seam = np.abs(p[:, 0] - 1.24) - 0.009
        rr = np.sqrt(p[:, 1] ** 2 + p[:, 2] ** 2)
        d = np.minimum(d, np.maximum(seam, np.abs(rr - 0.552) - 0.008))
        # мелкие заклёпки по шву
        for k in range(12):
            a = 2 * np.pi * k / 12
            c = np.array([1.24, 0.556 * np.cos(a), 0.556 * np.sin(a)])
            d = np.minimum(d, sd_sphere(p, c, 0.014))
        return d

    def mat(p, n):
        alb = paint_krab(p)
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        d = fbm(p * 2.8, 3)
        alb = grain_alb(alb, p, 0.06, 0.05)
        wear = np.clip((fbm(p * 30.0, 2) - 0.66) * 8.0, 0, 1)
        alb = alb * (1 - 0.06 * wear[:, None])
        rough = np.full(len(p), 0.26) + 0.10 * (d - 0.5) + 0.12 * wear
        metal = np.zeros(len(p))
        eye = (y > 0.66) & ((y - R - 0.10) ** 2 + (x - 0.62) ** 2 + z ** 2 < 0.08 ** 2)
        metal[eye] = 0.85
        rough[eye] = 0.22
        return alb, np.clip(rough, 0.10, 0.95), metal

    def bump(p):
        return 0.5 * fbm(p * 6.0, 2) + 0.3 * fbm(p * 20.0, 2)

    return Model(sdf, paint_krab, mat, bump, center=(1.0, 0.0, 0.0), radius=1.5, floor_y=-0.639)


def paint_udme(p):
    x = p[:, 0]
    olive = np.array([0.27, 0.37, 0.14])
    dark = np.array([0.15, 0.19, 0.08])
    col = np.tile(olive, (len(p), 1))
    col[x < 0.115] = dark
    tail = x > 3.15
    col[tail] = np.array([0.60, 0.61, 0.58])
    for s_ in (0.18, 1.30, 2.35, 2.88, 3.15):
        col[np.abs(x - s_) < 0.010] = olive * 0.42
    return col


def make_udme():
    hull_poly = [
        (0.11, 0.000), (0.11, 0.432), (0.18, 0.432), (0.20, 0.40),
        (2.88, 0.40), (2.96, 0.40), (3.08, 0.372), (3.22, 0.30),
        (3.34, 0.19), (3.40, 0.09), (3.42, 0.000),
    ]

    def sdf(p):
        d = sd_lathe_x(p, hull_poly)
        d = np.minimum(d, sd_cyl(p, np.array([0.055, 0.0, 0.0]), 0.452, 0.055, axis=0))
        for k in range(10):
            a = 2 * np.pi * k / 10
            c = np.array([0.055, 0.44 * np.cos(a), 0.44 * np.sin(a)])
            d = np.minimum(d, sd_round_box(p, c, np.array([0.05, 0.032, 0.042]), 0.012))
        for x in (0.88, 1.78):
            d = np.minimum(d, sd_round_box(p, np.array([x, 0.432, 0.0]), np.array([0.055, 0.042, 0.018]), 0.010))
        return d

    def mat(p, n):
        alb = paint_udme(p)
        x = p[:, 0]
        d = fbm(p * 2.2, 3)
        alb = grain_alb(alb, p, 0.07, 0.05)
        wear = np.clip((fbm(p * 30.0, 2) - 0.66) * 8.0, 0, 1)
        alb = alb * (1 - 0.07 * wear[:, None])
        rough = np.full(len(p), 0.20) + 0.10 * (d - 0.5) + 0.12 * wear
        metal = np.zeros(len(p))
        tail = x > 3.15
        metal[tail] = 0.88
        alb[tail] = np.array([0.58, 0.59, 0.56])
        rough[tail] = 0.16 + 0.12 * d[tail]
        return alb, np.clip(rough, 0.06, 0.95), metal

    def bump(p):
        return 0.42 * fbm(p * 7.0, 2) + 0.28 * fbm(p * 22.0, 2)

    return Model(sdf, paint_udme, mat, bump, center=(1.7, 0.0, 0.0), radius=1.98, floor_y=-0.459)


def paint_pma1a(p):
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    body = np.array([0.085, 0.086, 0.093])
    col = np.tile(body, (len(p), 1))
    top = y > 2 * 0.38 - 0.02
    for sx in (-0.95, 0.95):
        for sz in (-0.68, 0.68):
            m = top & (((x - sx) ** 2 + (z - sz) ** 2) < 0.080 ** 2)
            col[m] = body * 1.75
    return col


def make_pma1a():
    hy, hz = 0.38, 0.825

    def sdf(p):
        d = sd_round_box(p, np.array([0.0, hy, 0.0]), np.array([1.23, hy, hz]), 0.048)
        base = sd_round_box(p, np.array([0.0, 0.115, 0.0]), np.array([1.17, 0.115, 0.775]), 0.042)
        d = np.minimum(d, base)
        for zc, hx in ((-0.55, 0.92), (0.55, 0.92), (-0.18, 0.62), (0.18, 0.62)):
            d = np.minimum(d, sd_round_box(
                p, np.array([0.0, 2 * hy + 0.012, zc]), np.array([hx, 0.050, 0.052]), 0.035))
        # круглые пробки по углам (слегка выступают)
        for sx in (-0.95, 0.95):
            for sz in (-0.68, 0.68):
                d = np.minimum(d, sd_cyl(p, np.array([sx, 2 * hy + 0.004, sz]), 0.080, 0.006, axis=1))
        return d

    def mat(p, n):
        alb = paint_pma1a(p)
        d = fbm(p * 2.4, 3)
        alb = grain_alb(alb, p, 0.10, 0.07)
        dust = np.clip((fbm(p * 1.5 + 5.0, 3) - 0.55) * 2.4, 0, 1)
        alb = alb + dust[:, None] * np.array([0.075, 0.073, 0.070]) * 0.28
        rough = np.full(len(p), 0.17) + 0.18 * dust + 0.10 * (d - 0.5)
        scratch = np.clip((fbm(np.stack([p[:, 0] * 2.0, p[:, 1] * 16.0, p[:, 2] * 16.0], axis=1), 2) - 0.74) * 8.0, 0, 1)
        rough = rough + 0.25 * scratch
        metal = np.zeros(len(p))
        return alb, np.clip(rough, 0.10, 0.95), metal

    def bump(p):
        sc = fbm(np.stack([p[:, 0] * 2.0, p[:, 1] * 10.0, p[:, 2] * 10.0], axis=1), 2)
        return 0.55 * fbm(p * 8.0, 2) + 0.004 * sc

    return Model(sdf, paint_pma1a, mat, bump, center=(0.0, 0.45, 0.0), radius=1.82, floor_y=-0.004)


def paint_pma2(p):
    y = p[:, 1]
    r = np.sqrt(p[:, 0] ** 2 + p[:, 2] ** 2)
    body = np.array([0.41, 0.46, 0.28])
    dark = np.array([0.065, 0.063, 0.070])
    brass = np.array([0.78, 0.62, 0.25])
    col = np.tile(body, (len(p), 1))
    col[(y > 0.29) & (y <= 0.408) & (r < 0.172)] = dark
    pin = (y > 0.30) & (y < 0.375) & (r >= 0.120) & (r < 0.175) & (
        (np.abs(p[:, 0] - 0.16) < 0.028) | (np.abs(p[:, 0] + 0.15) < 0.028)) & (np.abs(p[:, 2]) < 0.05)
    col[pin] = brass
    return col


def make_pma2():
    def sdf(p):
        d = sd_cyl(p, np.array([0.0, 0.15, 0.0]), 0.34, 0.15, axis=1)
        d = np.minimum(d, sd_cyl(p, np.array([0.0, 0.292, 0.0]), 0.327, 0.018, axis=1))
        d = np.minimum(d, sd_cyl(p, np.array([0.0, 0.318, 0.0]), 0.150, 0.026, axis=1))
        r = np.sqrt(p[:, 0] ** 2 + p[:, 2] ** 2)
        cone = np.maximum(np.abs(p[:, 1] - 0.365) - 0.040, r - (0.145 - (p[:, 1] - 0.34) * 0.55))
        d = np.minimum(d, cone)
        for a in (0, 60, 120):
            ar = np.radians(a)
            ca, sa = np.cos(ar), np.sin(ar)
            q = p.copy()
            q[:, 0] = p[:, 0] * ca + p[:, 2] * sa
            q[:, 2] = -p[:, 0] * sa + p[:, 2] * ca
            d = np.minimum(d, sd_box(q, np.array([0.0, 0.425, 0.0]),
                                     np.array([0.160, 0.013, 0.026])))
        for sx, sz in ((0.165, 0.0), (-0.155, 0.0)):
            d = np.minimum(d, sd_cyl(p, np.array([sx, 0.335, sz]), 0.014, 0.03, axis=0))
        return d

    def mat(p, n):
        alb = paint_pma2(p)
        y = p[:, 1]
        r = np.sqrt(p[:, 0] ** 2 + p[:, 2] ** 2)
        d = fbm(p * 3.0, 3)
        alb = grain_alb(alb, p, 0.06, 0.05)
        chips = np.clip((fbm(p * 45.0, 2) - 0.74) * 9.0, 0, 1)
        alb = alb * (1 - chips[:, None] * 0.05)
        rough = np.full(len(p), 0.19) + 0.10 * (d - 0.5) + 0.20 * chips
        dark = (y > 0.29) & (r < 0.172)
        rough[dark] = 0.20
        metal = np.zeros(len(p))
        pin = (y > 0.30) & (y < 0.375) & (r >= 0.120) & (r < 0.175) & (
            (np.abs(p[:, 0] - 0.16) < 0.028) | (np.abs(p[:, 0] + 0.15) < 0.028)) & (np.abs(p[:, 2]) < 0.05)
        metal[pin] = 0.95
        rough[pin] = 0.20
        return alb, np.clip(rough, 0.12, 0.95), metal

    def bump(p):
        return 0.40 * fbm(p * 9.0, 2) + 0.25 * fbm(p * 26.0, 2)

    return Model(sdf, paint_pma2, mat, bump, center=(0.0, 0.25, 0.0), radius=0.78, floor_y=-0.004)


def make_pma3_tex():
    W = 512
    emb = Image.new('L', (W, W), 0)
    white = Image.new('L', (W, W), 0)
    de = ImageDraw.Draw(emb)
    dw = ImageDraw.Draw(white)
    font = font2 = None
    for path in ('C:/Windows/Fonts/arialbd.ttf', 'C:/Windows/Fonts/arial.ttf'):
        try:
            font = ImageFont.truetype(path, 52)
            font2 = ImageFont.truetype(path, 58)
            break
        except Exception:
            pass
    if font is None:
        font = font2 = ImageFont.load_default()
    t1 = 'ПМА-3'
    b1 = de.textbbox((0, 0), t1, font=font)
    de.text(((W - (b1[2] - b1[0])) / 2 - b1[0], 98 - b1[1]), t1, font=font, fill=255)
    t2 = '7501'
    b2 = dw.textbbox((0, 0), t2, font=font2)
    dw.text(((W - (b2[2] - b2[0])) / 2 - b2[0], 338 - b2[1]), t2, font=font2, fill=255)
    e = np.asarray(emb, dtype=np.float32) / 255.0
    w = np.asarray(white, dtype=np.float32) / 255.0
    return e, w


TEX_EMB, TEX_WHITE = make_pma3_tex()


def paint_pma3(p):
    y = p[:, 1]
    r = np.sqrt(p[:, 0] ** 2 + p[:, 2] ** 2)
    body = np.array([0.51, 0.48, 0.32])
    col = np.tile(body, (len(p), 1))
    col[y < 0.045] = np.array([0.055, 0.055, 0.055])
    top = y > 0.185
    u = p[:, 0] / 1.11 + 0.5
    v = p[:, 2] / 1.11 + 0.5
    wm = sample_tex(TEX_WHITE, u, v)
    em = sample_tex(TEX_EMB, u, v)
    col[top & (em > 0.45)] = np.array([0.68, 0.65, 0.47])
    col[top & (wm > 0.45)] = np.array([0.88, 0.87, 0.82])
    return col


def make_pma3():
    def sdf(p):
        d = sd_cyl(p, np.array([0.0, 0.10, 0.0]), 0.555, 0.10, axis=1)
        d = np.minimum(d, sd_cyl(p, np.array([0.0, 0.205, 0.0]), 0.555, 0.012, axis=1))
        d = np.maximum(d, -(sd_cyl(p, np.array([0.0, 0.216, 0.0]), 0.500, 0.012, axis=1)))
        d = np.minimum(d, sd_cyl(p, np.array([0.0, 0.216, 0.0]), 0.105, 0.020, axis=1))
        for a in (0, 90, 180, 270):
            ar = np.radians(a)
            q = p.copy()
            q[:, 0] = p[:, 0] * np.cos(ar) - p[:, 2] * np.sin(ar)
            q[:, 2] = p[:, 0] * np.sin(ar) + p[:, 2] * np.cos(ar)
            d = np.minimum(d, sd_cyl(q, np.array([0.118, 0.216, 0.0]), 0.032, 0.020, axis=1))
        return d

    def mat(p, n):
        alb = paint_pma3(p)
        y = p[:, 1]
        d = fbm(p * 3.0, 3)
        alb = grain_alb(alb, p, 0.06, 0.05)
        mud = np.clip((fbm(p * 40.0 + 3.0, 2) - 0.72) * 9.0, 0, 1)
        alb = alb * (1 - 0.05 * mud[:, None])
        rough = np.full(len(p), 0.28) + 0.10 * (d - 0.5) + 0.2 * mud
        rough[y < 0.045] = 0.85
        metal = np.zeros(len(p))
        return alb, np.clip(rough, 0.12, 0.95), metal

    def bump(p):
        h = 0.30 * fbm(p * 8.0, 2)
        y = p[:, 1]
        top = y > 0.185
        u = p[:, 0] / 1.11 + 0.5
        v = p[:, 2] / 1.11 + 0.5
        h = h + top * sample_tex(TEX_EMB, u, v) * 2.4 + top * sample_tex(TEX_WHITE, u, v) * 0.3
        return h

    return Model(sdf, paint_pma3, mat, bump, center=(0.0, 0.12, 0.0), radius=0.72, floor_y=-0.004)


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


LIGHTS = [
    # dir (to light), color, intensity
    (np.array([-0.42, 0.72, 0.55]), np.array([1.00, 0.97, 0.92]), 1.45),  # key
    (np.array([0.72, 0.30, 0.62]), np.array([0.78, 0.84, 0.96]), 0.40),   # fill
    (np.array([0.15, 0.45, -0.88]), np.array([1.00, 1.00, 1.00]), 0.55),  # rim
    (np.array([0.02, 1.00, 0.20]), np.array([1.00, 1.00, 0.99]), 0.45),   # top softbox
]
for _i in range(len(LIGHTS)):
    LIGHTS[_i] = (LIGHTS[_i][0] / np.linalg.norm(LIGHTS[_i][0]), LIGHTS[_i][1], LIGHTS[_i][2])


def ggx_spec(n, l, v, rough, f0):
    h = l + v
    h /= np.linalg.norm(h, axis=1, keepdims=True) + 1e-12
    ndh = np.clip(np.sum(n * h, axis=1), 0, 1)
    ndl = np.clip(np.sum(n * l, axis=1), 0, 1)
    ndv = np.clip(np.sum(n * v, axis=1), 1e-4, 1)
    vdh = np.clip(np.sum(v * h, axis=1), 0, 1)
    a = np.clip(rough, 0.04, 1.0) ** 2
    a2 = a * a
    den = (ndh * ndh) * (a2 - 1.0) + 1.0
    D = a2 / (np.pi * den * den + 1e-7)
    k = ((rough + 1.0) ** 2) / 8.0
    G = (ndl / (ndl * (1 - k) + k + 1e-6)) * (ndv / (ndv * (1 - k) + k + 1e-6))
    F = f0 + (1 - f0) * ((1 - vdh) ** 5)[:, None]
    return (D * G / (4 * ndl * ndv + 1e-4))[:, None] * F * ndl[:, None]


def soft_shadow(model, p, L, tmin=0.02, tmax=2.6, k=14.0, steps=44, max_t=None):
    res = np.ones(len(p))
    t = np.full(len(p), tmin)
    active = np.ones(len(p), dtype=bool)
    for _ in range(steps):
        if not active.any():
            break
        idx = np.where(active)[0]
        q = p[idx] + L[None, :] * t[idx, None]
        d = model.sdf(q)
        res[idx] = np.minimum(res[idx], np.clip(k * d / np.maximum(t[idx], 1e-3), 0, 1))
        t[idx] += np.clip(d, 0.015, 0.20)
        stop = (res[idx] < 0.005) | (t[idx] > (tmax if max_t is None else max_t))
        active[idx[stop]] = False
    return np.clip(res, 0, 1)


def sdf_ao(model, p, n):
    ao = np.ones(len(p))
    for i in range(5):
        h = 0.012 + 0.09 * (i ** 1.45)
        d = model.sdf(p + n * h)
        ao *= np.clip(1.0 - (h - d) * (1.0 / (h * 0.65)), 0.0, 1.0)
    return np.clip(ao, 0, 1)


def env_map(r, rough):
    """Процедурная студийная среда: слабый градиент + три прямоугольных софтбокса."""
    up = np.clip(r[:, 1], -1, 1)
    e = 0.02 + 0.09 * np.clip(up, 0, 1) + 0.03 * np.clip(-up, 0, 1)
    fade = np.clip(1.0 - rough * 1.8, 0.0, 1.0) ** 2
    for L, inten, size in ((LIGHTS[0][0], 6.0, 0.10), (LIGHTS[3][0], 4.5, 0.14), (LIGHTS[2][0], 3.0, 0.10)):
        c = np.clip(r @ L, -1, 1)
        edge = 1.0 - size
        t = np.clip((c - edge) / size, 0.0, 1.0)
        t = t * t * (3.0 - 2.0 * t)
        e = e + inten * t * fade
    return e


def render(model, W=768, H=768, eye=(2.4, 1.1, 4.2), target=(0.0, 0.25, 0.0), fov=26.0, ss=1.0,
           bg_top=0.88, bg_bot=0.78, floor_alb=0.80, env_refl=False):
    w, h = int(W * ss), int(H * ss)
    eye, f, r, u = look_at(eye, target)
    xs = (np.arange(w) + 0.5) / w * 2 - 1
    ys = 1 - (np.arange(h) + 0.5) / h * 2
    X, Y = np.meshgrid(xs, ys)
    th = np.tan(np.radians(fov) / 2)
    dirs = (f[None, :] + (X.reshape(-1, 1) * th) * r[None, :]
            + (Y.reshape(-1, 1) * th) * u[None, :])
    dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
    N = w * h
    ro = np.tile(eye, (N, 1))

    # ---- марш объекта
    oc = ro - model.center
    b = np.sum(oc * dirs, axis=1)
    c = np.sum(oc * oc, axis=1) - model.radius ** 2
    disc = b * b - c
    t = np.where(disc > 0, np.maximum(-b - np.sqrt(np.maximum(disc, 0)), 0.0), 1e9)
    tmax = np.where(disc > 0, -b + np.sqrt(np.maximum(disc, 0)), 0.0)
    hit = np.zeros(N, dtype=bool)
    t_hit = np.zeros(N)
    eps = 1.5e-4
    idx = np.where(disc > 0)[0]
    for _ in range(200):
        if len(idx) == 0:
            break
        p = ro[idx] + dirs[idx] * t[idx, None]
        d = model.sdf(p)
        hh = d < eps
        if hh.any():
            hit[idx[hh]] = True
            t_hit[idx[hh]] = t[idx[hh]]
        t[idx] = t[idx] + np.maximum(d, eps) * 0.95
        idx = idx[~(hh | (t[idx] > tmax[idx]))]

    # ---- фон (студийный градиент)
    grad = (Y.reshape(-1) * 0.5 + 0.5)
    bg = (bg_top + (bg_bot - bg_top) * grad) ** 2.2
    img = np.stack([bg, bg, bg * 0.995], axis=1)

    # ---- пол
    fy = model.floor_y
    dy = dirs[:, 1]
    tf = np.where(dy < -1e-4, (fy - eye[1]) / np.where(dy < -1e-4, dy, -1), -1.0)
    floor_m = (tf > 0) & (~hit | (tf < t_hit)) & (tf < 40)
    floor_idx = np.where(floor_m)[0]
    if len(floor_idx):
        pf = ro[floor_idx] + dirs[floor_idx] * tf[floor_idx, None]
        # тени/АО пола считаем на грубой сетке (каждый step-й пиксель по обеим осям)
        step = max(2, int(round(3 * ss)))
        gy = (np.arange(h) % step == 0)
        gx = (np.arange(w) % step == 0)
        gmask = (gy[:, None] & gx[None, :]).reshape(-1) & floor_m
        gidx = np.where(gmask)[0]
        pg = ro[gidx] + dirs[gidx] * tf[gidx, None]
        L0 = LIGHTS[0][0]
        soft = soft_shadow(model, pg + np.array([0, 0.002, 0]), L0, tmin=0.02, tmax=2.2, k=10, steps=30)
        shade = 0.30 + 0.70 * soft
        dsp = model.sdf(pg + np.array([0, 0.012, 0]))
        ao_f = np.clip(dsp * 3.0, 0, 1)
        shade = shade * (0.45 + 0.55 * ao_f)
        # грубая карта (gh x gw) и билинейная выборка
        gh = h // step + 1
        gw = w // step + 1
        cmap = np.zeros((gh, gw))
        cnt = np.zeros((gh, gw))
        cy = (gidx // w) // step
        cx = (gidx % w) // step
        cmap[cy, cx] += shade
        cnt[cy, cx] += 1
        filled = cnt > 0
        cmap[filled] /= cnt[filled]
        for _ in range(3):
            if filled.all():
                break
            for dy_, dx_ in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                src = np.roll(cmap, (dy_, dx_), axis=(0, 1))
                ok = np.roll(filled, (dy_, dx_), axis=(0, 1)) & ~filled
                cmap[ok] = src[ok]
                filled[ok] = True
        fy_ = (floor_idx // w) / step
        fx_ = (floor_idx % w) / step
        y0 = np.clip(np.floor(fy_).astype(int), 0, gh - 2)
        x0 = np.clip(np.floor(fx_).astype(int), 0, gw - 2)
        wy = np.clip(fy_ - y0, 0, 1)
        wx = np.clip(fx_ - x0, 0, 1)
        v00 = cmap[y0, x0]; v01 = cmap[y0, x0 + 1]
        v10 = cmap[y0 + 1, x0]; v11 = cmap[y0 + 1, x0 + 1]
        fshade = (v00 * (1 - wx) + v01 * wx) * (1 - wy) + (v10 * (1 - wx) + v11 * wx) * wy
        fl = (floor_alb ** 2.2) * fshade[:, None] * np.array([1.0, 0.995, 0.985])[None, :]
        fl = fl * (0.82 + 0.18 * np.clip(1 - tf[floor_idx] / 14.0, 0, 1))[:, None]
        img[floor_idx] = fl

    # ---- объект
    idx = np.where(hit)[0]
    if len(idx):
        p = ro[idx] + dirs[idx] * t_hit[idx, None]
        hstep = 1e-3
        n = np.zeros((len(idx), 3))
        for k in range(3):
            dp = np.zeros(3)
            dp[k] = hstep
            n[:, k] = (model.sdf(p + dp) - model.sdf(p - dp)) / (2 * hstep)
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        # bump через градиент высоты
        bh = 0.0045
        hp = model.bump(p)
        grad_h = np.zeros((len(idx), 3))
        for k in range(3):
            dp = np.zeros(3)
            dp[k] = bh
            grad_h[:, k] = (model.bump(p + dp) - model.bump(p - dp)) / (2 * bh)
        grad_h -= n * np.sum(grad_h * n, axis=1, keepdims=True)
        n = n - 0.0012 * grad_h
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12

        alb, rough, metal = model.mat(p, n)
        alb = np.clip(alb, 0, 1) ** 2.2
        v = -dirs[idx]
        ao = sdf_ao(model, p, n)
        sh_key = soft_shadow(model, p + n * 0.004, LIGHTS[0][0], tmin=0.01, tmax=2.0, k=16, steps=40)
        col = np.zeros((len(idx), 3))
        # hemisphere ambient
        sky = np.array([0.34, 0.36, 0.40])
        ground = np.array([0.16, 0.15, 0.13])
        amb = sky[None, :] * (0.5 + 0.5 * n[:, 1:2]) + ground[None, :] * (0.5 - 0.5 * n[:, 1:2])
        col += alb * (1 - metal[:, None]) * amb * ao[:, None]
        col += (alb * metal[:, None] + 0.04 * (1 - metal[:, None])) * amb * ao[:, None]
        for li, (L, lc, lint) in enumerate(LIGHTS):
            ndl = np.clip(n @ L, 0, 1)
            if li == 0:
                vis = sh_key
            else:
                vis = np.ones(len(idx))
            cdir = lc * lint
            f0 = 0.04 * (1 - metal[:, None]) + alb * metal[:, None]
            diff = alb * (1 - metal[:, None]) * (ndl * vis)[:, None] * cdir[None, :]
            spec = ggx_spec(n, L, v, rough, f0) * vis[:, None] * cdir[None, :]
            col += diff + spec
        # rim / fresnel от окружающего света
        ndv = np.clip(np.sum(n * v, axis=1), 0, 1)
        fres = (1 - ndv) ** 4
        col += fres[:, None] * np.array([0.20, 0.22, 0.26])[None, :] * ao[:, None] * (0.5 + 0.5 * n[:, 1:2])
        if env_refl:
            refl = dirs[idx] - 2 * np.sum(dirs[idx] * n, axis=1, keepdims=True) * n
            refl /= np.linalg.norm(refl, axis=1, keepdims=True) + 1e-12
            e = env_map(refl, rough)
            f0 = 0.04 * (1 - metal[:, None]) + alb * metal[:, None]
            fenv = f0 + (1 - f0) * (fres ** 0.75)[:, None]
            col += e[:, None] * fenv * ao[:, None] * (1 - 0.55 * np.clip(rough, 0, 1))[:, None]
        img[idx] = col

    # тонмаппинг + гамма
    img = np.clip(img, 0, None)
    img = 1.0 - np.exp(-img * 1.05)
    img = np.clip(img, 0, 1) ** (1 / 2.2)
    # виньетка
    rx = X.reshape(-1) * 0.9
    ry = Y.reshape(-1) * 0.9
    vig = 1 - 0.16 * np.clip(rx * rx + ry * ry, 0, 1.2)
    img = img * vig[:, None]

    out = (np.clip(img, 0, 1).reshape(h, w, 3) * 255).astype(np.uint8)
    im = Image.fromarray(out)
    if ss != 1.0:
        im = im.resize((W, H), Image.Resampling.LANCZOS)
    return im



CAM = {
    'plt2': dict(eye=(3.25, 1.20, 2.95), target=(0.95, -0.04, 0.0), fov=30),
    'plt2b': dict(eye=(3.95, 1.15, 2.15), target=(1.05, -0.02, 0.0), fov=32),
    'plt2c': dict(eye=(3.55, 0.50, 0.85), target=(1.15, -0.02, 0.0), fov=32),
    'krab': dict(eye=(0.35, 1.35, 4.75), target=(0.95, -0.10, 0.0), fov=30),
    'udme': dict(eye=(0.95, 3.70, 7.10), target=(1.68, -0.05, 0.0), fov=30),
    'pma1a': dict(eye=(3.0, 3.1, 4.5), target=(0.0, 0.30, 0.0), fov=30),
    'pma2': dict(eye=(1.05, 1.05, 2.05), target=(0.0, 0.20, 0.0), fov=30),
    'pma3': dict(eye=(0.75, 1.25, 1.85), target=(0.0, 0.10, 0.0), fov=32),
}


MAKERS = {
    'plt2': make_plt2, 'plt2b': make_plt2, 'plt2c': make_plt2,
    'krab': make_krab, 'udme': make_udme,
    'pma1a': make_pma1a, 'pma2': make_pma2, 'pma3': make_pma3,
}

TARGETS = [
    ('mine-audit-v26-su-plt-4m', 'reconstruction-v454-plt-4m', 'plt2'),
    ('mine-audit-v26-su-plt-5', 'reconstruction-v454-plt-5', 'plt2b'),
    ('mine-audit-v26-su-plt-6', 'reconstruction-v454-plt-6', 'plt2c'),
    ('ordnance-v27-krab-m-oboznachenie-ne-podtverzhdeno', 'reconstruction-v454-krab-m', 'krab'),
    ('ordnance-v27-udm-3-oboznachenie-ne-podtverzhdeno', 'reconstruction-v454-udm-3', 'udme'),
    ('mine-audit-v25-yu-pmb-1', 'reconstruction-v454-pmb-1', 'pma1a'),
    ('mine-audit-v25-yu-pmb-2', 'reconstruction-v454-pmb-2', 'pma2'),
    ('mine-audit-v25-yu-pmb-3', 'reconstruction-v454-pmb-3', 'pma3'),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--reuse', action='store_true',
                        help='не рендерить заново, взять готовые PNG из build/catalog455-renders')
    args = parser.parse_args()

    WORK.mkdir(parents=True, exist_ok=True)
    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {c['id']: c for c in data['cards']}

    rendered = []
    for card_id, image_id, key in TARGETS:
        card = cards[card_id]
        image = next((i for i in card['images'] if i['id'] == image_id), None)
        if image is None:
            raise RuntimeError(f'{card_id}: нет изображения {image_id}')
        t0 = time.time()
        out = WORK / (image_id + '.png')
        if not (args.reuse and out.is_file()):
            im = render(MAKERS[key](), W=SIZE, H=SIZE, ss=SS, **CAM[key])
            im.save(out)
        rendered.append((card, image, out))
        print('рендер:', image_id, '%.0fs' % (time.time() - t0))
    print('всего рендеров:', len(rendered))

    if not args.apply:
        print(NL + 'сухой прогон: PNG в build/catalog455-renders, каталог не изменён')
        return 0

    for card, image, out in rendered:
        raster = Image.open(out).convert('RGB')
        raster.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        raster.save(ASSETS / image['localPath'], 'WEBP', quality=90, method=6)
        miniature = raster.copy()
        miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
        miniature.save(ASSETS / image['thumbnailPath'], 'WEBP', quality=84, method=6)
        image['width'] = raster.width
        image['height'] = raster.height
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
