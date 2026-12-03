"""全局配置：33 个关键点 / 骨架连接关系 / 业务常量。"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
UPLOADS_DIR = DATA_DIR / "uploads"
RUNS_DIR = DATA_DIR / "runs"
MODELS_DIR = ROOT / "models"
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"

for _d in (DATA_DIR, UPLOADS_DIR, RUNS_DIR, MODELS_DIR, TEMPLATES_DIR):
    _d.mkdir(parents=True, exist_ok=True)

MODEL_URL_TMPL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "{name}/float16/latest/{name}.task"
)
MODEL_VARIANTS = {
    "lite": "pose_landmarker_lite",
    "full": "pose_landmarker_full",
    "heavy": "pose_landmarker_heavy",
}
DEFAULT_MODEL = "full"

LANDMARKS = [
    (0, "nose", "鼻尖"),
    (1, "left_eye_inner", "左眼内角"),
    (2, "left_eye", "左眼"),
    (3, "left_eye_outer", "左眼外角"),
    (4, "right_eye_inner", "右眼内角"),
    (5, "right_eye", "右眼"),
    (6, "right_eye_outer", "右眼外角"),
    (7, "left_ear", "左耳"),
    (8, "right_ear", "右耳"),
    (9, "mouth_left", "左嘴角"),
    (10, "mouth_right", "右嘴角"),
    (11, "left_shoulder", "左肩"),
    (12, "right_shoulder", "右肩"),
    (13, "left_elbow", "左肘"),
    (14, "right_elbow", "右肘"),
    (15, "left_wrist", "左腕"),
    (16, "right_wrist", "右腕"),
    (17, "left_pinky", "左小指"),
    (18, "right_pinky", "右小指"),
    (19, "left_index", "左食指"),
    (20, "right_index", "右食指"),
    (21, "left_thumb", "左拇指"),
    (22, "right_thumb", "右拇指"),
    (23, "left_hip", "左髋"),
    (24, "right_hip", "右髋"),
    (25, "left_knee", "左膝"),
    (26, "right_knee", "右膝"),
    (27, "left_ankle", "左踝"),
    (28, "right_ankle", "右踝"),
    (29, "left_heel", "左脚跟"),
    (30, "right_heel", "右脚跟"),
    (31, "left_foot_index", "左脚尖"),
    (32, "right_foot_index", "右脚尖"),
]

LM = {name: idx for idx, name, _ in LANDMARKS}
LM_CN = {idx: cn for idx, _, cn in LANDMARKS}

POSE_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 7),
    (0, 4), (4, 5), (5, 6), (6, 8),
    (9, 10),
    (11, 12), (11, 13), (13, 15), (15, 17), (15, 19), (15, 21), (17, 19),
    (12, 14), (14, 16), (16, 18), (16, 20), (16, 22), (18, 20),
    (11, 23), (12, 24), (23, 24),
    (23, 25), (25, 27), (27, 29), (27, 31), (29, 31),
    (24, 26), (26, 28), (28, 30), (28, 32), (30, 32),
]

VIS_THRESHOLD = 0.5
