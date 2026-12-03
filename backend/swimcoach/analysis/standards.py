"""教练参考标准（经验区间，供评分基线用）。"""

from typing import Dict, Optional, Tuple

Target = Tuple[Optional[float], Optional[float]]

_GENERIC: Dict[str, Target] = {
    "valid_ratio": (0.60, None),
    "hip_angle_p50": (163.0, None),
    "knee_angle_p50": (140.0, None),
    "arm_asym_deg": (None, 14.0),
    "head_angle_p50": (138.0, 195.0),
}

FREESTYLE_MALE: Dict[str, Target] = {
    **_GENERIC,
    "elbow_angle_pull_mean": (88.0, 128.0),
    "elbow_angle_p25": (None, 150.0),
    "elbow_lag_p90": (None, 0.10),
    "midline_cross_max": (None, 0.22),
    "stroke_rate_spm": (32.0, 56.0),
    "shoulder_roll_p90": (22.0, 60.0),
}

FREESTYLE_FEMALE: Dict[str, Target] = {
    **_GENERIC,
    "elbow_angle_pull_mean": (85.0, 125.0),
    "elbow_angle_p25": (None, 148.0),
    "elbow_lag_p90": (None, 0.12),
    "midline_cross_max": (None, 0.20),
    "stroke_rate_spm": (34.0, 58.0),
    "shoulder_roll_p90": (25.0, 62.0),
}

_TABLE = {
    ("freestyle", "male"): FREESTYLE_MALE,
    ("freestyle", "female"): FREESTYLE_FEMALE,
}


def get_targets(stroke: str, sex: str) -> Dict[str, Target]:
    return dict(_TABLE.get((stroke, sex), _GENERIC))
