"""
Deterministic procedural texture generator for TimeLens (Godot + Blender rebuild).
Ports all 9 textures from Unity's ProcTex.cs using vectorized NumPy and saves PNGs.
"""
from __future__ import annotations

import os
import numpy as np
from PIL import Image


OUT_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "assets", "textures")
)


def _hash_2d(xi: np.ndarray, yi: np.ndarray, seed: int) -> np.ndarray:
    """Deterministic 32-bit integer hash matching ProcTex.Hash."""
    x = xi.astype(np.int64)
    y = yi.astype(np.int64)
    h = (x * 374761393 + y * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    h = h.astype(np.uint32)
    h = ((h ^ (h >> np.uint32(13))) * np.uint32(1274126177)) & np.uint32(0xFFFFFFFF)
    h = h ^ (h >> np.uint32(16))
    return (h & np.uint32(0x7FFFFFFF)).astype(np.float32) / float(0x7FFFFFFF)


def _vnoise(x: np.ndarray, y: np.ndarray, seed: int) -> np.ndarray:
    xi = np.floor(x).astype(np.int64)
    yi = np.floor(y).astype(np.int64)
    fx = x - xi
    fy = y - yi
    u = fx * fx * (3.0 - 2.0 * fx)
    v = fy * fy * (3.0 - 2.0 * fy)
    a = _hash_2d(xi, yi, seed)
    b = _hash_2d(xi + 1, yi, seed)
    c = _hash_2d(xi, yi + 1, seed)
    d = _hash_2d(xi + 1, yi + 1, seed)
    ab = a + (b - a) * u
    cd = c + (d - c) * u
    return ab + (cd - ab) * v


def _fbm(x: np.ndarray, y: np.ndarray, octaves: int, seed: int) -> np.ndarray:
    total = np.zeros_like(x, dtype=np.float32)
    amp = 0.5
    freq = 1.0
    for i in range(octaves):
        total += _vnoise(x * freq, y * freq, seed + i * 31) * amp
        freq *= 2.0
        amp *= 0.5
    return total


def _uv_grid(size: int) -> tuple[np.ndarray, np.ndarray]:
    coords = (np.arange(size, dtype=np.float32) + 0.5) / float(size)
    u, v = np.meshgrid(coords, coords)
    # Flip v vertically for PNG top-down row order so UV (0,0) bottom-left matches Unity/glTF
    v = 1.0 - v
    return u, v


def _cream(n: np.ndarray) -> np.ndarray:
    m = 0.93 + 0.07 * n
    return np.stack([m, m * 0.988, m * 0.965], axis=-1)


def _save_rgba(name: str, rgb: np.ndarray, alpha: np.ndarray | None = None) -> str:
    os.makedirs(OUT_DIR, exist_ok=True)
    h, w = rgb.shape[:2]
    if alpha is None:
        a = np.ones((h, w, 1), dtype=np.float32)
    else:
        a = alpha[..., None]
    rgba = np.concatenate([np.clip(rgb, 0.0, 1.0), np.clip(a, 0.0, 1.0)], axis=-1)
    img = Image.fromarray((rgba * 255.0).astype(np.uint8), mode="RGBA")
    path = os.path.join(OUT_DIR, f"{name}.png")
    img.save(path)
    return path


def gen_marble(size: int = 512) -> str:
    u, v = _uv_grid(size)
    n = _fbm(u * 5.0, v * 5.0, 4, 11)
    w = _fbm(u * 2.3 + n * 1.9, v * 2.3 + n * 1.4, 5, 29)
    vein = np.power(1.0 - np.abs(w * 2.0 - 1.0), 14.0)
    base_tone = 0.945 + 0.045 * (n - 0.5)
    c = np.stack([base_tone, base_tone * 0.985, base_tone * 0.955], axis=-1)
    grey = np.array([0.55, 0.58, 0.62], dtype=np.float32)
    t = (vein * 0.55)[..., None]
    rgb = c * (1.0 - t) + grey * t
    return _save_rgba("Marble", rgb)


def gen_paving(size: int = 512) -> str:
    u, v = _uv_grid(size)
    n = _fbm(u * 4.0, v * 4.0, 3, 71)
    base_tone = 0.90 + 0.06 * n
    c = np.stack([base_tone, base_tone * 0.99, base_tone * 0.965], axis=-1)
    fx = (u * 4.0) % 1.0
    fy = (v * 4.0) % 1.0
    seam = np.minimum(np.minimum(fx, 1.0 - fx), np.minimum(fy, 1.0 - fy))
    c[seam < 0.008] *= 0.82
    grain = _hash_2d((u * 512.0).astype(np.int64), (v * 512.0).astype(np.int64), 5)
    c[grain > 0.985] *= 0.9
    return _save_rgba("Paving", c)


def gen_sandstone(size: int = 512) -> str:
    u, v = _uv_grid(size)
    n = _fbm(u * 7.0, v * 7.0, 4, 43)
    band = 0.5 + 0.5 * np.sin(v * 40.0 + n * 6.0)
    grain = _hash_2d((u * 512.0).astype(np.int64), (v * 512.0).astype(np.int64), 17)
    base = np.array([0.50, 0.29, 0.23], dtype=np.float32)
    c = base * (0.78 + 0.20 * n + 0.05 * band)[..., None]
    quartz = np.array([0.85, 0.70, 0.55], dtype=np.float32)
    mask_hi = grain > 0.995
    c[mask_hi] = c[mask_hi] * 0.5 + quartz * 0.5
    c[grain < 0.006] *= 0.7
    return _save_rgba("Sandstone", c)


def gen_inlay(size: int = 512) -> str:
    u, v = _uv_grid(size)
    bg = _cream(_fbm(u * 6.0, v * 6.0, 3, 3) * 0.8 + 0.2)
    gx = (u * 4.0) % 1.0 - 0.5
    gy = (v * 4.0) % 1.0 - 0.5
    r = np.sqrt(gx * gx + gy * gy) * 2.0
    th = np.arctan2(gy, gx)
    petal = np.abs(np.cos(th * 4.0))
    flower = 0.52 * (0.45 + 0.55 * petal)

    rgb = bg.copy()
    # Outline ring
    outline_mask = (r >= flower) & (r < flower + 0.035)
    rgb[outline_mask] = rgb[outline_mask] * 0.55 + np.array([0.2, 0.2, 0.22]) * 0.45

    # Leaves
    leaf = np.abs(np.cos(th * 8.0 + 1.2))
    leaf_mask = (r > 0.62) & (r < 0.90) & (leaf > 0.965) & (r >= flower)
    rgb[leaf_mask] = rgb[leaf_mask] * 0.15 + np.array([0.16, 0.28, 0.17]) * 0.85

    # Petals
    fl_mask = r < flower
    edge = np.clip((flower - r) * 14.0, 0.0, 1.0)[..., None]
    p_col_a = np.array([0.38, 0.10, 0.10], dtype=np.float32)
    p_col_b = np.array([0.62, 0.22, 0.16], dtype=np.float32)
    petals = p_col_a * (1.0 - petal[..., None]) + p_col_b * petal[..., None]
    blended = bg * (1.0 - edge) + petals * edge
    rgb[fl_mask] = blended[fl_mask]
    return _save_rgba("Inlay", rgb)


def gen_band(size: int = 512) -> str:
    u, v = _uv_grid(size)
    bg = np.array([0.10, 0.13, 0.21], dtype=np.float32)
    gold = np.array([0.80, 0.63, 0.30], dtype=np.float32)
    y = v - 0.5
    wave = 0.16 * np.sin(u * np.pi * 12.0)
    d = np.abs(y - wave)
    stem = np.abs(y + 0.02 - 0.10 * np.sin(u * np.pi * 12.0 + 1.4))

    c = np.broadcast_to(bg, (size, size, 3)).copy()
    c[d < 0.025] = gold
    c[(d >= 0.025) & (stem < 0.012)] = gold * 0.9
    c[np.abs(y) > 0.40] = gold * 0.8
    n = _hash_2d((u * 512.0).astype(np.int64), (v * 512.0).astype(np.int64), 9)
    c *= (0.92 + 0.12 * n)[..., None]
    return _save_rgba("Band", c)


def gen_floor(size: int = 1024) -> str:
    u, v = _uv_grid(size)
    n = _fbm(u * 5.0, v * 5.0, 3, 5)
    bg = _cream(n * 0.8 + 0.2)
    cx = u - 0.5
    cy = v - 0.5
    r = np.sqrt(cx * cx + cy * cy)
    th = np.arctan2(cy, cx)
    line = np.array([0.24, 0.25, 0.27], dtype=np.float32)
    red = np.array([0.42, 0.14, 0.13], dtype=np.float32)
    green = np.array([0.15, 0.27, 0.16], dtype=np.float32)

    bg[(r > 0.455) & (r < 0.468)] = line
    bg[(r > 0.438) & (r < 0.445)] = red
    star_r = 0.27 + 0.10 * np.cos(th * 8.0)
    bg[np.abs(r - star_r) < 0.006] = line
    star2_r = 0.14 + 0.06 * np.cos(th * 8.0 + np.pi / 8.0)
    bg[np.abs(r - star2_r) < 0.005] = red
    bg[(r > 0.315) & (r < 0.40) & (np.abs(np.cos(th * 16.0)) > 0.985)] = green
    return _save_rgba("Floor", bg)


def gen_jali(size: int = 512) -> str:
    u, v = _uv_grid(size)
    gx = (u * 3.0) % 1.0 - 0.5
    gy = (v * 3.0) % 1.0 - 0.5
    r = np.sqrt(gx * gx + gy * gy) * 2.0
    th = np.arctan2(gy, gx)
    star = 0.34 + 0.20 * np.cos(th * 8.0)
    hole = r < star
    ch = np.abs(np.cos(th * 8.0))
    hole = hole | ((r < 0.95) & (ch > 0.995))
    aa = np.clip(np.abs(r - star) / 0.02, 0.0, 1.0) * 0.6 + 0.4
    alpha = np.where(hole, 0.0, aa)
    rgb = _cream(_fbm(u * 8.0, v * 8.0, 2, 57))
    return _save_rgba("Jali", rgb, alpha)


def gen_grass(size: int = 512) -> str:
    u, v = _uv_grid(size)
    n = _fbm(u * 6.0, v * 6.0, 5, 91)
    clump = _fbm(u * 18.0, v * 15.0, 3, 27)
    blades = _fbm(u * 48.0, v * 44.0, 2, 13)
    a = np.array([0.23, 0.34, 0.14], dtype=np.float32)
    b = np.array([0.34, 0.45, 0.19], dtype=np.float32)
    t = np.clip(n * 0.55 + clump * 0.32 + blades * 0.15, 0.0, 1.0)[..., None]
    c = a * (1.0 - t) + b * t
    c *= (0.94 + 0.10 * blades)[..., None]
    return _save_rgba("Grass", c)


def gen_water_normal(size: int = 256) -> str:
    coords = np.arange(size, dtype=np.float32) / float(size)
    u, v = np.meshgrid(coords, 1.0 - coords)
    dx = np.cos((u * 6.0 + v * 3.0) * np.pi * 2.0) * 6.0 * np.pi * 2.0 * 0.02
    dy = np.cos((u * -2.0 + v * 7.0) * np.pi * 2.0) * 7.0 * np.pi * 2.0 * 0.02
    nx = -dx
    ny = -dy
    nz = np.ones_like(nx)
    norm = np.sqrt(nx * nx + ny * ny + nz * nz)
    rgb = np.stack(
        [(nx / norm) * 0.5 + 0.5, (ny / norm) * 0.5 + 0.5, (nz / norm) * 0.5 + 0.5],
        axis=-1,
    )
    return _save_rgba("WaterNormal", rgb)


def generate_all() -> list[str]:
    return [
        gen_marble(),
        gen_paving(),
        gen_sandstone(),
        gen_inlay(),
        gen_band(),
        gen_floor(),
        gen_jali(),
        gen_grass(),
        gen_water_normal(),
    ]


if __name__ == "__main__":
    paths = generate_all()
    for p in paths:
        print("GENERATED:", p)
