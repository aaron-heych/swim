"""对比服务：加载两组 landmarks → 时间轴对齐 → 骨架叠加对比图。

两种模式：
- template   学员 run vs PRIVATE/PUBLIC 模板的预计算 landmarks
- self       两个 run 的 landmarks 前后对比

产物目前返回 PIL Image 列表（用于 PDF 报告或对比页展示）；
如果是视频输出可以用 OpenCV 把两帧合成再写 mp4，当前版本先做图片帧。
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Tuple

import cv2
import numpy as np
from PIL import Image


COLOR_A = (0, 200, 0)    # 标准：绿色 (BGR)
COLOR_B = (0, 0, 255)    # 学员：红色 (BGR)
LM_RADIUS = 4
LINE_THICKNESS = 2


def _draw_skeleton(frame: np.ndarray, pts: np.ndarray, color: Tuple[int, int, int],
                   connections: List[Tuple[int, int]]) -> np.ndarray:
    h, w = frame.shape[:2]
    vis = ~np.isnan(pts).any(axis=-1)
    px = (pts * np.array([w, h])).astype(int)
    for a, b in connections:
        if vis[a] and vis[b]:
            cv2.line(frame, tuple(px[a]), tuple(px[b]), color, LINE_THICKNESS)
    for i in range(pts.shape[0]):
        if vis[i]:
            cv2.circle(frame, tuple(px[i]), LM_RADIUS, color, -1)
    return frame


def _load_seq(path: str) -> Tuple[np.ndarray, np.ndarray]:
    """从 npz 载入 (N,33,2) points + (height,width)。"""
    d = np.load(path)
    pts = d["points"].astype(np.float64)     # (N,33,2) 归一化
    # 用 frame 0 估一个画面尺寸（没存元数据时默认 1280x720）
    w, h = 1280, 720
    return pts, (h, w)


def _align_time(a: np.ndarray, b: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """简单线性对齐到较短序列长度。"""
    n = min(len(a), len(b))
    if n == 0:
        return a, b
    idx_a = np.linspace(0, len(a) - 1, n).round().astype(int)
    idx_b = np.linspace(0, len(b) - 1, n).round().astype(int)
    return a[idx_a], b[idx_b]


def compare_sequences(landmarks_a: str, landmarks_b: str,
                      num_frames: int = 6) -> List[Image.Image]:
    """返回若干帧叠加对比图（PIL RGB）。"""
    from swimcoach.config import POSE_CONNECTIONS

    a, (ha, wa) = _load_seq(landmarks_a)
    b, (hb, wb) = _load_seq(landmarks_b)
    # 统一画布尺寸（用大的）
    h, w = max(ha, hb), max(wa, wb)

    a, b = _align_time(a, b)
    n = len(a)
    if n == 0:
        return []

    pick_idx = np.linspace(0, n - 1, min(num_frames, n)).round().astype(int)
    frames: List[Image.Image] = []
    for i in pick_idx:
        canvas = np.full((h, w, 3), 245, dtype=np.uint8)   # 浅灰背景
        # 先画 A（标准），再画 B（学员），颜色区分
        canvas = _draw_skeleton(canvas, a[i], COLOR_A, POSE_CONNECTIONS)
        canvas = _draw_skeleton(canvas, b[i], COLOR_B, POSE_CONNECTIONS)
        # 标签
        cv2.putText(canvas, "STANDARD (green)", (10, 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLOR_A, 2)
        cv2.putText(canvas, "STUDENT (red)", (10, 50),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLOR_B, 2)
        frames.append(Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)))
    return frames


def compare_self(landmarks_a: str, landmarks_b: str,
                 num_frames: int = 4) -> List[Image.Image]:
    """前后对比：左右分屏。"""
    from swimcoach.config import POSE_CONNECTIONS

    a, (ha, wa) = _load_seq(landmarks_a)
    b, (hb, wb) = _load_seq(landmarks_b)
    h, w = max(ha, hb), max(wa, wb)
    a, b = _align_time(a, b)
    n = len(a)
    if n == 0:
        return []

    pick_idx = np.linspace(0, n - 1, min(num_frames, n)).round().astype(int)
    frames: List[Image.Image] = []
    for i in pick_idx:
        left = np.full((h, w, 3), 245, dtype=np.uint8)
        right = np.full((h, w, 3), 245, dtype=np.uint8)
        _draw_skeleton(left, a[i], (80, 80, 80), POSE_CONNECTIONS)
        _draw_skeleton(right, b[i], (20, 100, 200), POSE_CONNECTIONS)
        cv2.putText(left, "BEFORE", (10, 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (80, 80, 80), 2)
        cv2.putText(right, "AFTER", (10, 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (20, 100, 200), 2)
        merged = np.concatenate([left, right], axis=1)
        frames.append(Image.fromarray(cv2.cvtColor(merged, cv2.COLOR_BGR2RGB)))
    return frames
