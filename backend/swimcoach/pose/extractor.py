"""姿态提取：MediaPipe Pose Landmarker (VIDEO 模式) → 33 关键点时间序列。"""

from __future__ import annotations

import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

import numpy as np

from ..config import DEFAULT_MODEL, MODEL_URL_TMPL, MODEL_VARIANTS, MODELS_DIR


ProgressCB = Optional[Callable[[float, str], None]]


def ensure_model(variant: str = DEFAULT_MODEL) -> Path:
    if variant not in MODEL_VARIANTS:
        raise ValueError(f"未知模型档位: {variant}")
    name = MODEL_VARIANTS[variant]
    path = MODELS_DIR / f"{name}.task"
    if path.exists() and path.stat().st_size > 1024 * 1024:
        return path
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    url = MODEL_URL_TMPL.format(name=name)
    tmp = path.with_suffix(".part")
    urllib.request.urlretrieve(url, tmp)
    tmp.replace(path)
    return path


@dataclass
class PoseSequence:
    points: np.ndarray          # (N, 33, 2)
    visibility: np.ndarray      # (N, 33)
    times: np.ndarray           # (N,) 秒
    frame_indices: np.ndarray   # (N,)
    fps: float
    width: int
    height: int
    meta: dict = field(default_factory=dict)

    def __len__(self) -> int:
        return int(self.points.shape[0])

    @property
    def duration(self) -> float:
        if len(self) < 2:
            return 0.0
        return float(self.times[-1] - self.times[0])

    def points_aspect(self) -> np.ndarray:
        pts = self.points.astype(np.float64).copy()
        if self.width > 0 and self.height > 0:
            pts[..., 0] *= (self.width / self.height)
        return pts

    def save(self, path: Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            path,
            points=self.points.astype(np.float32),
            visibility=self.visibility.astype(np.float32),
            times=self.times.astype(np.float32),
            frame_indices=self.frame_indices.astype(np.int32),
        )

    @classmethod
    def load(cls, path: Path, meta: Optional[dict] = None) -> "PoseSequence":
        d = np.load(Path(path), allow_pickle=False)
        meta = meta or {}
        return cls(
            points=d["points"].astype(np.float64),
            visibility=d["visibility"].astype(np.float64),
            times=d["times"].astype(np.float64),
            frame_indices=d["frame_indices"].astype(np.int64),
            fps=float(meta.get("fps", 30.0)),
            width=int(meta.get("width", 1280)),
            height=int(meta.get("height", 720)),
            meta=meta,
        )


class PoseExtractor:
    def __init__(self, model_variant: str = DEFAULT_MODEL, min_visibility: float = 0.5):
        import mediapipe as mp
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision

        self._mp = mp
        model_path = ensure_model(model_variant)
        options = vision.PoseLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=str(model_path)),
            running_mode=vision.RunningMode.VIDEO,
            num_poses=1,
            min_pose_detection_confidence=min_visibility,
            min_pose_presence_confidence=min_visibility,
            min_tracking_confidence=min_visibility,
            output_segmentation_masks=False,
        )
        self._landmarker = vision.PoseLandmarker.create_from_options(options)

    def close(self) -> None:
        self._landmarker.close()

    def __enter__(self) -> "PoseExtractor":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def extract(
        self,
        video_path: str | Path,
        sample_fps: Optional[float] = None,
        max_frames: Optional[int] = None,
        start_s: float = 0.0,
        end_s: Optional[float] = None,
        progress: ProgressCB = None,
    ) -> PoseSequence:
        import cv2

        video_path = str(video_path)
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise RuntimeError(f"无法打开视频: {video_path}")

        src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

        step = max(1, int(round(src_fps / sample_fps))) if sample_fps else 1
        first = int(round(start_s * src_fps))
        last = int(round(end_s * src_fps)) if end_s else total

        points, vis, times, idxs = [], [], [], []
        i = 0
        kept = 0
        t0 = time.time()
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if i < first:
                i += 1
                continue
            if last and i >= last:
                break
            if (i - first) % step != 0:
                i += 1
                continue

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = self._mp.Image(
                image_format=self._mp.ImageFormat.SRGB, data=rgb
            )
            ts_ms = int(round(i * 1000.0 / src_fps))
            result = self._landmarker.detect_for_video(mp_image, ts_ms)

            if result.pose_landmarks:
                lm = result.pose_landmarks[0]
                pts = np.array([[p.x, p.y] for p in lm], dtype=np.float64)
                v = np.array(
                    [getattr(p, "visibility", 1.0) for p in lm], dtype=np.float64
                )
            else:
                pts = np.full((33, 2), np.nan)
                v = np.zeros(33)

            points.append(pts)
            vis.append(v)
            times.append(i / src_fps)
            idxs.append(i)
            kept += 1
            i += 1

            if max_frames and kept >= max_frames:
                break
            if progress and kept % 10 == 0:
                progress(min(kept / max((last - first), 1), 0.99), f"已解析 {kept} 帧")

        cap.release()

        if not points:
            raise RuntimeError("视频中没有读到任何帧")

        return PoseSequence(
            points=np.stack(points),
            visibility=np.stack(vis),
            times=np.asarray(times),
            frame_indices=np.asarray(idxs),
            fps=float(src_fps),
            width=width or 1280,
            height=height or 720,
            meta={
                "source": video_path,
                "src_fps": float(src_fps),
                "sample_fps": float(sample_fps) if sample_fps else float(src_fps),
                "frame_step": int(step),
                "frames": int(len(points)),
                "width": int(width),
                "height": int(height),
            },
        )
