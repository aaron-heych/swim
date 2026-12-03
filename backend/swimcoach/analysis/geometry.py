"""基础几何运算（支持批量 numpy）。"""

from __future__ import annotations

import numpy as np


def norm(v: np.ndarray, axis: int = -1) -> np.ndarray:
    return np.linalg.norm(v, axis=axis)


def angle_at(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    """向量 ba 与 bc 的夹角（度），b 为顶点。"""
    v1 = a - b
    v2 = c - b
    n1 = np.linalg.norm(v1, axis=-1)
    n2 = np.linalg.norm(v2, axis=-1)
    cos = np.sum(v1 * v2, axis=-1) / np.maximum(n1 * n2, 1e-9)
    cos = np.clip(cos, -1.0, 1.0)
    ang = np.degrees(np.arccos(cos))
    ang = np.where((n1 < 1e-9) | (n2 < 1e-9), np.nan, ang)
    return ang


def smooth(a: np.ndarray, win: int = 5) -> np.ndarray:
    a = np.asarray(a, dtype=float)
    if win <= 1 or a.size < win:
        return a
    kernel = np.ones(win) / win
    pad = win // 2
    padded = np.pad(a, (pad, pad), mode="edge")
    return np.convolve(padded, kernel, mode="valid")[: a.size]


def nanmean(a: np.ndarray, default: float = float("nan")) -> float:
    a = np.asarray(a, dtype=float)
    a = a[np.isfinite(a)]
    return float(a.mean()) if a.size else default


def nanpercentile(a: np.ndarray, q: float, default: float = float("nan")) -> float:
    a = np.asarray(a, dtype=float)
    a = a[np.isfinite(a)]
    return float(np.percentile(a, q)) if a.size else default
