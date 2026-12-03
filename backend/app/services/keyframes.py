"""分析视频关键动作截图：生成关键动作骨架图（仰泳 4 张，其余 5 张），并按标准泳姿给出评价。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

# 简化骨架：头、肩、肘、腕、髋、膝、踝
BODY_CONNECTIONS: list[tuple[int, int]] = [
    (11, 12),
    (11, 13), (13, 15),
    (12, 14), (14, 16),
    (11, 23), (12, 24), (23, 24),
    (23, 25), (25, 27),
    (24, 26), (26, 28),
]
BODY_IDS = sorted({0} | {i for pair in BODY_CONNECTIONS for i in pair})
HIGHLIGHT_JOINTS = {13, 14, 25, 26}
# 左右手臂链路与腿部/躯干链路分开绘制，便于区分“评价的是哪只手”
ARM_PAIRS: dict[str, tuple[tuple[int, int], ...]] = {
    "left": ((11, 13), (13, 15)),
    "right": ((12, 14), (14, 16)),
}
ARM_PAIR_SET = {pair for pairs in ARM_PAIRS.values() for pair in pairs}
CACHE_VERSION = 18
VIS_THRESHOLD = 0.35
DRAW_THRESHOLD = 0.2
MAX_WIDTH = 1280
FONT_CANDIDATES = [
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/simsun.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/arphic/ukai.ttc",
]

STROKE_NAMES = {
    "FREESTYLE": "自由泳",
    "BREASTSTROKE": "蛙泳",
    "BACKSTROKE": "仰泳",
    "BUTTERFLY": "蝶泳",
    "MIXED": "混合泳",
}

# 技术点 key：标准标注、自动匹配、前端展示共用
PHASE_TITLES: dict[str, str] = {
    "EXTENSION": "手臂前伸",
    "CATCH": "高肘抱水",
    "PUSH": "水下推水",
    "BREATH": "换气位置",
    "POSTURE": "整体姿态",
}
PHASE_BY_TITLE = {title: key for key, title in PHASE_TITLES.items()}

# 参考帧相似度：各阶段参与比较的手臂特征权重
PHASE_ARM_WEIGHTS: dict[str, dict[str, float]] = {
    "EXTENSION": {"reach": 0.45, "elbow": 0.30, "torso": 0.15, "lift": 0.10},
    "CATCH": {"lift": 0.40, "elbow": 0.30, "reach": 0.20, "torso": 0.10},
    "PUSH": {"behind_hip": 0.45, "elbow": 0.25, "torso": 0.20, "reach": 0.10},
}
REFERENCE_DISTANCE_LIMIT = 0.38

# 关键动作参考区间（度）：elbow 为肘关节角，torso 为肩-髋-踝夹角（越大身体越直）
PHASE_STANDARDS: dict[str, dict[str, dict[str, Any]]] = {
    "FREESTYLE": {
        "手臂前伸": {"elbow": (155, 180), "torso": (155, 180), "hint": "手臂充分前伸，头、肩、髋、踝保持一条直线"},
        "高肘抱水": {"elbow": (80, 135), "torso": (150, 180), "hint": "高肘抱水，肘高于手，身体保持流线"},
        "水下推水": {"elbow": (95, 150), "torso": (150, 180), "hint": "沿身体中线加速推水，避免拖肘"},
        "换气位置": {"elbow": None, "torso": (140, 180), "head": (20, 95), "hint": "换气时沿身体轴转头，口鼻出水，避免抬头过高破坏流线"},
        "整体姿态": {"elbow": None, "torso": (160, 180), "hint": "身体拉长，减少屈髋与塌腰"},
    },
    "BREASTSTROKE": {
        "手臂前伸": {"elbow": (150, 180), "torso": (150, 180), "hint": "滑行阶段双臂前伸，身体拉直"},
        "高肘抱水": {"elbow": (85, 150), "torso": (140, 180), "hint": "外划抱水后收手，躯干保持稳定"},
        "水下推水": {"elbow": (85, 150), "torso": (140, 180), "hint": "内收推水，配合收腿准备蹬夹"},
        "换气位置": {"elbow": None, "torso": (135, 180), "head": (30, 100), "hint": "抬头换气下颌前伸，腰背不过度反弓"},
        "整体姿态": {"elbow": None, "torso": (150, 180), "hint": "蹬夹结束后身体伸展滑行"},
    },
    "BACKSTROKE": {
        "手臂前伸": {"elbow": (150, 180), "torso": (155, 180), "hint": "手臂入水后充分前伸，身体平直"},
        "高肘抱水": {"elbow": (85, 145), "torso": (150, 180), "hint": "屈肘抱水，髋部抬起贴近水面"},
        "水下推水": {"elbow": (95, 155), "torso": (150, 180), "hint": "沿体侧推水，避免身体左右摆动"},
        "整体姿态": {"elbow": None, "torso": (160, 180), "hint": "髋部抬起，身体保持流线"},
    },
    "BUTTERFLY": {
        "手臂前伸": {"elbow": (150, 180), "torso": (150, 180), "hint": "双臂同步入水前伸，胸部下压"},
        "高肘抱水": {"elbow": (85, 145), "torso": (145, 180), "hint": "双臂同步高肘抱水，保持身体波浪"},
        "水下推水": {"elbow": (95, 155), "torso": (145, 180), "hint": "同步推水并配合第二次打腿"},
        "换气位置": {"elbow": None, "torso": (135, 180), "head": (30, 100), "hint": "抬头换气时下颌前伸，避免腰背过度反弓"},
        "整体姿态": {"elbow": None, "torso": (150, 180), "hint": "出水后身体充分伸展，减少阻力"},
    },
}

DEFAULT_STANDARD: dict[str, Any] = {
    "elbow": None,
    "torso": (155, 180),
    "head": None,
    "hint": "保持核心稳定、身体拉长，减少不必要的屈髋",
}

_GRADE_RANK = {"优秀": 0, "良好": 1, "需改进": 2}


def _load_font(size: int):
    for candidate in FONT_CANDIDATES:
        if Path(candidate).exists():
            try:
                return ImageFont.truetype(candidate, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _mid(xy: np.ndarray, vis: np.ndarray, a: int, b: int) -> Optional[np.ndarray]:
    if vis[a] >= VIS_THRESHOLD and vis[b] >= VIS_THRESHOLD:
        return (xy[a] + xy[b]) / 2.0
    return None


def _tri_angle(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> Optional[float]:
    v1 = a - b
    v2 = c - b
    m1 = float(np.linalg.norm(v1))
    m2 = float(np.linalg.norm(v2))
    if m1 < 1e-6 or m2 < 1e-6:
        return None
    cos = float(np.dot(v1, v2) / (m1 * m2))
    return float(np.degrees(np.arccos(max(-1.0, min(1.0, cos)))))


def _angle(points: np.ndarray, vis: np.ndarray, a: int, b: int, c: int,
           width: int, height: int) -> Optional[float]:
    if min(vis[a], vis[b], vis[c]) < VIS_THRESHOLD:
        return None
    xy = points * np.array([width, height], dtype=np.float64)
    return _tri_angle(xy[a], xy[b], xy[c])


def _torso_angle(points: np.ndarray, vis: np.ndarray, width: int, height: int) -> Optional[float]:
    """肩-髋-踝的夹角，优先使用左右中点，单侧被遮挡时退化为可用一侧。"""
    xy = points * np.array([width, height], dtype=np.float64)
    shoulder = _mid(xy, vis, 11, 12)
    hip = _mid(xy, vis, 23, 24)
    ankle = _mid(xy, vis, 27, 28)
    if shoulder is not None and hip is not None and ankle is not None:
        return _tri_angle(shoulder, hip, ankle)
    values = [value for value in (
        _angle(points, vis, 11, 23, 27, width, height),
        _angle(points, vis, 12, 24, 28, width, height),
    ) if value is not None]
    return max(values) if values else None


def _reference_scale(points: np.ndarray, vis: np.ndarray, width: int, height: int,
                     indices: list[int] | range) -> Optional[float]:
    """用整段视频肩-髋距离的中位数作为稳定尺度，避免单帧关节点塌缩导致归一化失真。"""
    lengths: list[float] = []
    for i in indices:
        xy = points[i] * np.array([width, height], dtype=np.float64)
        ids = (11, 12, 23, 24)
        if min(vis[i][k] for k in ids) < VIS_THRESHOLD:
            continue
        if any(not (-0.02 <= points[i][k][0] <= 1.02 and -0.02 <= points[i][k][1] <= 1.02)
               for k in ids):
            continue
        shoulder = (xy[11] + xy[12]) / 2.0
        hip = (xy[23] + xy[24]) / 2.0
        lengths.append(float(np.linalg.norm(shoulder - hip)))
    return float(np.median(lengths)) if lengths else None


def _frame_feature(points: np.ndarray, vis: np.ndarray, width: int, height: int,
                   reference: Optional[float] = None) -> Optional[dict[str, Any]]:
    """计算单帧的划水特征：手臂前伸量、高肘程度、推水位置、头部换气姿态。"""
    xy = points * np.array([width, height], dtype=np.float64)
    for index in (0, 11, 12, 15, 16, 23, 24):
        if vis[index] < VIS_THRESHOLD:
            continue
        if not (-0.02 <= points[index][0] <= 1.02 and -0.02 <= points[index][1] <= 1.02):
            return None

    shoulder_mid = _mid(xy, vis, 11, 12)
    hip_mid = _mid(xy, vis, 23, 24)
    if shoulder_mid is None or hip_mid is None:
        return None
    axis = shoulder_mid - hip_mid
    torso_len = float(np.linalg.norm(axis))
    ref = reference if reference and reference > 0 else torso_len
    if torso_len < max(16.0, min(width, height) * 0.05) or torso_len < ref * 0.4:
        return None
    scale = min(max(torso_len, ref * 0.6), ref * 1.6)
    axis = axis / torso_len

    arms: dict[str, dict[str, float]] = {}
    for side, (s, e, w) in (("left", (11, 13, 15)), ("right", (12, 14, 16))):
        if min(vis[s], vis[e], vis[w]) < VIS_THRESHOLD:
            continue
        shoulder, elbow, wrist = xy[s], xy[e], xy[w]
        angle = _tri_angle(shoulder, elbow, wrist)
        if angle is None or angle < 35.0:
            continue
        hand = wrist - shoulder
        chord = float(np.linalg.norm(hand))
        if chord < scale * 0.18:
            continue
        reach = float(np.dot(hand, axis)) / scale
        # 肘部到肩-腕连线的垂距 / 弦长，越大说明肘部抬得越高（高肘抱水）
        cross = abs(float(hand[0] * (elbow[1] - shoulder[1])
                          - hand[1] * (elbow[0] - shoulder[0])))
        lift = (cross / chord) / max(chord, 1.0)
        behind_hip = float(np.dot(hip_mid - wrist, axis)) / scale
        wrist_y = float(wrist[1] - shoulder_mid[1]) / scale
        arms[side] = {
            "elbow": angle,
            "reach": reach,
            "lift": lift,
            "behind_hip": behind_hip,
            "wrist_y": wrist_y,
            "visibility": float(min(vis[s], vis[e], vis[w])),
            # 肩-腕像素弦长（按躯干尺度归一）：侧拍时靠近镜头的手臂更长，可作为“近侧”判据
            "extent": chord / max(scale, 1.0),
        }
    if not arms:
        return None

    head_dev = None
    nose_lift = None
    if vis[0] >= VIS_THRESHOLD:
        head = xy[0] - shoulder_mid
        dist = float(np.linalg.norm(head))
        if dist > scale * 0.12:
            cos = float(np.dot(head, axis) / dist)
            head_dev = float(np.degrees(np.arccos(max(-1.0, min(1.0, cos)))))
        nose_lift = float((shoulder_mid[1] - xy[0][1]) / scale)

    return {
        "arms": arms,
        "torso": _torso_angle(points, vis, width, height),
        "head_dev": head_dev,
        "nose_lift": nose_lift,
        "count": int((vis >= VIS_THRESHOLD).sum()),
        "torso_len": round(torso_len, 2),
    }


def _elbow_symmetry(feature: dict[str, Any]) -> Optional[float]:
    arms = feature.get("arms") or {}
    if "left" in arms and "right" in arms:
        return abs(arms["left"]["elbow"] - arms["right"]["elbow"]) / 180.0
    return None


def _action_arm_score(arm: dict[str, float], title: str) -> Optional[float]:
    """按技术点判断哪条手臂在“做动作”，同时兼顾关键点置信度与近侧手臂。

    侧拍自由泳时一手在镜头近侧、一手被躯干遮挡；远侧手臂关键点容易漂移。
    因此可见度（visibility）与手臂展开长度（extent）给较高权重，
    保证评价对象是画面里真正看得清、也确实在做该动作的那只手。
    """
    visibility = float(arm.get("visibility", 0.5))
    extent = min(max(float(arm.get("extent", 0.6)), 0.2), 1.4) / 1.4
    # 关键点太不可信的手臂不作为评价对象，避免高亮/评价到几乎看不见的远侧手臂
    if visibility < 0.45:
        return None
    if title == "高肘抱水":
        if not (50.0 <= arm["elbow"] <= 150.0):
            return None
        lift = min(max(arm["lift"], 0.0), 0.8) / 0.8
        closeness = 1.0 - abs(arm["elbow"] - 105.0) / 105.0
        return 0.50 * visibility + 0.20 * extent + 0.18 * lift + 0.12 * closeness
    if title == "水下推水":
        if arm["reach"] > 0.2:
            return None
        push = min(max(-arm["reach"], 0.0), 1.5) / 1.5
        return (0.50 * visibility + 0.20 * extent + 0.20 * push
                + 0.10 * min(max(arm["behind_hip"], 0.0), 1.0))
    if title == "手臂前伸":
        if arm["elbow"] < 115.0 or arm["reach"] < -0.1:
            return None
        reach = min(max(arm["reach"], 0.0), 1.2) / 1.2
        return 0.45 * visibility + 0.20 * extent + 0.25 * reach + 0.10 * (arm["elbow"] / 180.0)
    return visibility


def _select_action_arm(feature: Optional[dict[str, Any]], title: str
                       ) -> Optional[dict[str, Any]]:
    if not feature:
        return None
    arms = feature.get("arms") or {}
    if not arms:
        return None
    best_side: Optional[str] = None
    best_score: Optional[float] = None
    for side, arm in arms.items():
        score = _action_arm_score(arm, title)
        if score is not None and (best_score is None or score > best_score):
            best_side, best_score = side, score
    if best_side is None:
        best_side = max(arms, key=lambda side: arms[side].get("visibility", 0.0))
        best_score = 0.5 * arms[best_side].get("visibility", 0.0)
    # 若选中的是远侧、低置信度手臂，而另一只手更清晰可见，则改评清晰可见的一侧
    sides = list(arms)
    if len(sides) == 2:
        other = "right" if best_side == "left" else "left"
        if (arms[best_side].get("visibility", 0.0) < 0.5
                and arms[other].get("visibility", 0.0) > 0.6
                and _action_arm_score(arms[other], title) is not None):
            best_side = other
            best_score = _action_arm_score(arms[other], title)
    near = True
    if len(sides) == 2:
        other = "right" if best_side == "left" else "left"
        # 只有明显比另一只手不可见时才标记为“远侧”，避免两臂都清晰时误标
        near = arms[best_side].get("visibility", 0.0) >= (
            arms[other].get("visibility", 0.0) - 0.15)
    return {
        "side": best_side,
        "arm": arms[best_side],
        "confidence": float(arms[best_side].get("visibility", 0.0)),
        "score": float(best_score or 0.0),
        "near": near,
    }


def _reference_distance(feature: dict[str, Any], phase: str,
                        reference: dict[str, Any]) -> Optional[float]:
    """当前帧与教练标准帧的特征距离，越小越接近。"""
    if phase in PHASE_ARM_WEIGHTS:
        weights = PHASE_ARM_WEIGHTS[phase]
        ref_arms = reference.get("arms") or {}
        if not ref_arms:
            return None
        # 教练标准帧已记录动作臂时，只用同一侧手臂比较，避免左右手互相串位
        ref_side = reference.get("action_side")
        if ref_side in ("left", "right") and ref_side in ref_arms and ref_side in feature["arms"]:
            pairs = [(feature["arms"][ref_side], ref_arms[ref_side])]
        else:
            pairs = [(arm, ref_arm) for ref_arm in ref_arms.values()
                     for arm in feature["arms"].values()]
        best: Optional[float] = None
        for arm, ref_arm in pairs:
            total = 0.0
            weight_sum = 0.0
            for key, span in (("reach", 1.5), ("lift", 0.6),
                              ("behind_hip", 1.5), ("elbow", 180.0)):
                weight = weights.get(key, 0.0)
                if weight and key in arm and key in ref_arm:
                    total += weight * abs(arm[key] - ref_arm[key]) / span
                    weight_sum += weight
            weight = weights.get("torso", 0.0)
            if (weight and feature["torso"] is not None
                    and reference.get("torso") is not None):
                total += weight * abs(feature["torso"] - reference["torso"]) / 180.0
                weight_sum += weight
            # 优先匹配识别置信度更高的手臂，避免远侧手臂关键点漂移
            visibility = arm.get("visibility")
            if visibility is not None:
                total += 0.08 * (1.0 - visibility)
                weight_sum += 0.08
            if weight_sum:
                dist = total / weight_sum
                best = dist if best is None else min(best, dist)
        return best

    if phase == "BREATH":
        total = 0.0
        weight_sum = 0.0
        if reference.get("head_dev") is not None and feature["head_dev"] is not None:
            total += 0.45 * abs(feature["head_dev"] - reference["head_dev"]) / 180.0
            weight_sum += 0.45
        if reference.get("nose_lift") is not None and feature["nose_lift"] is not None:
            total += 0.30 * abs(feature["nose_lift"] - reference["nose_lift"]) / 1.0
            weight_sum += 0.30
        if reference.get("torso") is not None and feature["torso"] is not None:
            total += 0.25 * abs(feature["torso"] - reference["torso"]) / 180.0
            weight_sum += 0.25
        return total / weight_sum if weight_sum else None

    if phase == "POSTURE":
        if reference.get("torso") is None or feature["torso"] is None:
            return None
        ref_count = reference.get("count") or feature["count"]
        total = 0.6 * abs(feature["torso"] - reference["torso"]) / 180.0
        total += 0.2 * abs(feature["count"] - ref_count) / 33.0
        current_sym = _elbow_symmetry(feature)
        ref_sym = _elbow_symmetry(reference)
        if current_sym is not None and ref_sym is not None:
            total += 0.2 * abs(current_sym - ref_sym)
        return total

    return None


def _phase_plausible(feature: dict[str, Any], phase: str) -> bool:
    arms = feature.get("arms") or {}
    if not arms:
        return False
    # 躯干角过小说明身体被折叠或腿部关键点识别错位，不用于教学对比
    if feature["torso"] is not None and feature["torso"] < 80.0:
        return False
    if phase == "EXTENSION":
        return any(arm["elbow"] >= 110 and arm["reach"] > -0.1 for arm in arms.values())
    if phase == "CATCH":
        return any(40.0 <= arm["elbow"] <= 160.0 for arm in arms.values())
    if phase == "PUSH":
        return any(arm["reach"] < 0.2 for arm in arms.values())
    if phase == "BREATH":
        return feature["torso"] is None or feature["torso"] >= 100.0
    if phase == "POSTURE":
        return feature["count"] >= 18
    return True


def _select_moments(points: np.ndarray, vis: np.ndarray, times: np.ndarray,
                    width: int, height: int, stroke: str = "MIXED",
                    reference_features: Optional[dict[str, dict[str, Any]]] = None
                    ) -> list[dict[str, Any]]:
    counts = (vis >= VIS_THRESHOLD).sum(axis=1)
    candidates = [int(i) for i in np.where(counts >= 18)[0]]
    if candidates:
        # 去掉开头/结尾的过渡画面（入场、出水、镜头切换）
        inner = [i for i in candidates if float(times[i] - times[0]) >= 1.0
                 and float(times[-1] - times[i]) >= 1.0]
        if len(inner) >= 5:
            candidates = inner

    scale = _reference_scale(points, vis, width, height, candidates)
    features: dict[int, dict[str, Any]] = {}
    for i in candidates:
        feature = _frame_feature(points[i], vis[i], width, height, scale)
        if feature is not None:
            features[i] = feature
    if not features:
        return []

    selected: list[tuple[int, str]] = []
    used: set[int] = set()
    reference_features = reference_features or {}

    def add(index: int, phase: str) -> bool:
        used.add(index)
        selected.append((index, phase))
        return True

    def pick(phase: str, score_fn) -> bool:
        scored: list[tuple[int, float]] = []
        for index, feature in features.items():
            if index in used:
                continue
            if feature["torso"] is not None and feature["torso"] < 80.0:
                continue
            score = score_fn(feature)
            if score is not None:
                scored.append((index, float(score)))
        if not scored:
            return False
        scored.sort(key=lambda item: item[1], reverse=True)
        for spacing in (0.6, 0.4, 0.25, 0.1):
            for index, _ in scored:
                if index in used:
                    continue
                if all(abs(float(times[index] - times[other])) >= spacing for other in used):
                    return add(index, phase)
        return add(scored[0][0], phase)

    def pick_reference(phase: str, reference: dict[str, Any]) -> bool:
        scored: list[tuple[int, float]] = []
        for index, feature in features.items():
            if index in used or not _phase_plausible(feature, phase):
                continue
            distance = _reference_distance(feature, phase, reference)
            if distance is not None:
                scored.append((index, float(distance)))
        if not scored:
            return False
        scored.sort(key=lambda item: item[1])
        if scored[0][1] > REFERENCE_DISTANCE_LIMIT:
            return False
        for spacing in (0.6, 0.4, 0.25, 0.1):
            for index, _ in scored:
                if index in used:
                    continue
                if all(abs(float(times[index] - times[other])) >= spacing for other in used):
                    return add(index, phase)
        return add(scored[0][0], phase)

    def best_arm(feature: dict[str, Any], fn) -> Optional[float]:
        best: Optional[float] = None
        for arm in feature["arms"].values():
            value = fn(arm)
            if value is not None:
                best = value if best is None else max(best, value)
        return best

    def extension_strict(feature):
        return best_arm(feature, lambda arm: (
            arm["reach"] + arm["elbow"] / 900.0
            if arm["elbow"] >= 145 and arm["reach"] > 0.2 else None))

    def extension_relaxed(feature):
        return best_arm(feature, lambda arm: (
            arm["reach"] if arm["elbow"] >= 125 and arm["reach"] > 0.0 else None))

    def extension_final(feature):
        return best_arm(feature, lambda arm: arm["reach"] if arm["reach"] > -0.2 else None)

    def catch_strict(feature):
        return best_arm(feature, lambda arm: (
            arm["lift"] + 0.4 * (1.0 - abs(arm["elbow"] - 105.0) / 75.0)
            if 60 <= arm["elbow"] <= 140 and -0.2 <= arm["reach"] <= 0.9 else None))

    def catch_relaxed(feature):
        return best_arm(feature, lambda arm: (
            arm["lift"] if 45 <= arm["elbow"] <= 155 and -0.45 <= arm["reach"] <= 1.2 else None))

    def catch_final(feature):
        return best_arm(feature, lambda arm: -arm["elbow"])

    def push_strict(feature):
        return best_arm(feature, lambda arm: (
            -arm["reach"] + 0.25 * max(0.0, min(arm["behind_hip"], 1.0))
            if 55 <= arm["elbow"] <= 170 and arm["reach"] <= -0.05 else None))

    def push_relaxed(feature):
        return best_arm(feature, lambda arm: (
            -arm["reach"] if 40 <= arm["elbow"] <= 175 and arm["reach"] <= 0.05 else None))

    def push_final(feature):
        return best_arm(feature, lambda arm: -arm["reach"])

    def breath_score(feature):
        """换气以头部绕身体轴转动为主：必须真的在转头，且身体基本保持流线。"""
        dev = feature["head_dev"]
        if dev is None or dev < 15.0:
            return None
        if feature["torso"] is not None and feature["torso"] < 140:
            return None
        lift_raw = feature["nose_lift"]
        # 鼻尖低于肩线说明在低头，不是换气
        if lift_raw is not None and lift_raw < -0.05:
            return None
        lift = max(lift_raw or 0.0, 0.0)
        torso = feature["torso"] or 0.0
        return dev + 40.0 * lift + 0.05 * torso

    def breath_final(feature):
        dev = feature["head_dev"] or 0.0
        lift = max(feature["nose_lift"] or 0.0, 0.0)
        return dev + 40.0 * lift

    def posture_strict(feature):
        if feature["torso"] is None or feature["torso"] < 145 or feature["count"] < 22:
            return None
        return feature["torso"] + feature["count"] * 0.4

    def posture_relaxed(feature):
        if feature["torso"] is None or feature["torso"] < 125:
            return None
        return feature["torso"] + feature["count"] * 0.2

    def posture_final(feature):
        baseline = feature["torso"] if feature["torso"] is not None else 0.0
        return baseline + feature["count"] * 0.2

    heuristics = {
        "EXTENSION": (extension_strict, extension_relaxed, extension_final),
        "CATCH": (catch_strict, catch_relaxed, catch_final),
        "PUSH": (push_strict, push_relaxed, push_final),
        "BREATH": (breath_score, breath_score, breath_final),
        "POSTURE": (posture_strict, posture_relaxed, posture_final),
    }
    phases = ["EXTENSION", "CATCH", "PUSH"]
    if stroke != "BACKSTROKE":
        phases.append("BREATH")

    # 优先用教练标准帧的特征做相似度匹配，匹配不到再退回启发式
    for phase in phases:
        if phase == "BREATH":
            # 换气标准帧可能取错，头部动作直接按启发式找最明显的转头帧
            if not pick(phase, breath_score):
                pick(phase, breath_final)
            continue
        reference = reference_features.get(phase)
        if reference and pick_reference(phase, reference):
            continue
        strict, relaxed, final = heuristics[phase]
        if not pick(phase, strict):
            if not pick(phase, relaxed):
                pick(phase, final)

    return [{"index": index, "phase": phase, "title": PHASE_TITLES[phase]}
            for index, phase in selected]


def _rate(value: float, low: float, high: float) -> str:
    if low <= value <= high:
        return "优秀"
    margin = max(10.0, (high - low) * 0.28)
    if low - margin <= value <= high + margin:
        return "良好"
    return "需改进"


def _reference_elbow(angles: dict[str, Any], title: str) -> Optional[float]:
    side = angles.get("action_side")
    if side == "left" and angles.get("left_elbow") is not None:
        return float(angles["left_elbow"])
    if side == "right" and angles.get("right_elbow") is not None:
        return float(angles["right_elbow"])
    values = [v for v in (angles.get("left_elbow"), angles.get("right_elbow"))
              if v is not None]
    if not values:
        return None
    return min(values) if title in ("高肘抱水", "水下推水") else max(values)


def _evaluate(stroke: str, title: str, angles: dict[str, Any],
              reference: Optional[dict[str, Any]] = None,
              feature: Optional[dict[str, Any]] = None,
              action: Optional[dict[str, Any]] = None) -> dict[str, str]:
    standard = dict(PHASE_STANDARDS.get(stroke, {}).get(title) or DEFAULT_STANDARD)
    reference = reference or {}
    targets = reference.get("targets") or {}
    relevant = {
        "手臂前伸": ("elbow", "torso"),
        "高肘抱水": ("elbow", "torso"),
        "水下推水": ("elbow", "torso"),
        "换气位置": ("torso", "head"),
        "整体姿态": ("torso",),
    }.get(title, ("elbow", "torso"))
    if isinstance(targets, dict):
        for key in relevant:
            value = targets.get(key)
            if isinstance(value, (list, tuple)) and len(value) == 2:
                low, high = value
                if low is not None and high is not None:
                    standard[key] = (float(low), float(high))

    # 教练没有显式设置区间时，用标准帧实测角度 ± 容差生成目标区间
    ref_angles = reference.get("angles") or {}
    if "elbow" in relevant and "elbow" not in targets:
        ref_elbow = _reference_elbow(ref_angles, title)
        if ref_elbow is not None:
            standard["elbow"] = (max(0.0, ref_elbow - 20.0), min(180.0, ref_elbow + 20.0))
    if "torso" in relevant and "torso" not in targets and ref_angles.get("torso") is not None:
        ref_torso = float(ref_angles["torso"])
        standard["torso"] = (max(120.0, ref_torso - 10.0), min(180.0, ref_torso + 10.0))
    if "head" in relevant and "head" not in targets and ref_angles.get("head_dev") is not None:
        ref_head = float(ref_angles["head_dev"])
        standard["head"] = (max(0.0, ref_head - 15.0), min(180.0, ref_head + 15.0))

    parts: list[str] = []
    grades: list[str] = []

    elbow_range = standard.get("elbow")
    if elbow_range:
        if action is None:
            action = _select_action_arm(feature, title)
        elbow: Optional[float] = None
        arm = "动作臂"
        confidence: Optional[float] = None
        if action and action["arm"].get("elbow") is not None:
            elbow = float(action["arm"]["elbow"])
            side_key = action["side"] if action["side"] in ("left", "right") else None
            arm = "左臂" if side_key == "left" else "右臂"
            confidence = float(action["confidence"])
            if action.get("near") is False:
                arm += "（画面远侧）"
            if confidence < 0.5:
                arm += "（识别置信度偏低）"
        else:
            values = [v for v in (angles.get("left_elbow"), angles.get("right_elbow"))
                      if v is not None]
            if values:
                elbow = min(values) if title in ("高肘抱水", "水下推水") else max(values)
                arm = "屈肘一侧" if title in ("高肘抱水", "水下推水") else "较直一侧"
        if elbow is not None:
            low, high = elbow_range
            grade = _rate(elbow, low, high)
            grades.append(grade)
            if grade == "优秀":
                parts.append(f"{arm}肘角 {elbow:.0f}°，处于标准区间 {low:.0f}–{high:.0f}°，动作到位")
            elif elbow < low:
                if title in ("高肘抱水", "水下推水"):
                    parts.append(f"{arm}肘角 {elbow:.0f}°，小于 {low:.0f}°，手臂弯曲偏多，抱水与推水效率会下降")
                else:
                    parts.append(f"{arm}肘角 {elbow:.0f}°，小于 {low:.0f}°，手臂伸展不足")
            else:
                parts.append(f"{arm}肘角 {elbow:.0f}°，大于 {high:.0f}°，手臂过直，缺少高肘抱水")
            if confidence is not None and confidence < 0.5:
                parts.append(f"该侧手臂关键点识别置信度 {confidence:.2f}，建议换拍摄角度或人工复核")

    torso_range = standard.get("torso")
    torso = angles.get("torso")
    if torso_range and torso is not None:
        low, high = torso_range
        grade = _rate(torso, low, high)
        grades.append(grade)
        if grade == "优秀":
            parts.append(f"躯干 {torso:.0f}°，身体流线良好")
        elif torso < low:
            parts.append(f"躯干 {torso:.0f}°，低于 {low:.0f}°，存在屈髋或塌腰，注意收腹伸展")
        else:
            parts.append(f"躯干 {torso:.0f}°，高于 {high:.0f}°，腰背反弓偏大，注意核心稳定")

    head_range = standard.get("head")
    head_dev = angles.get("head_dev")
    if head_range and head_dev is not None:
        low, high = head_range
        grade = _rate(head_dev, low, high)
        grades.append(grade)
        if grade == "优秀":
            parts.append(f"头部转动 {head_dev:.0f}°，换气姿态清晰")
        elif head_dev < low:
            parts.append(f"头部转动 {head_dev:.0f}°，小于 {low:.0f}°，换气时转头不足，注意沿身体轴转动")
        else:
            parts.append(f"头部转动 {head_dev:.0f}°，大于 {high:.0f}°，抬头过高，容易破坏流线")

    hint = reference.get("notes") or standard["hint"]
    drills = str(reference.get("drills") or "").strip()
    suffix = "。标准要点：" + hint + "。"
    if drills:
        suffix += " 分解训练：" + drills + "。"

    if not grades:
        return {
            "grade": "待评估",
            "text": "关键点被遮挡，暂无法给出角度评价" + suffix,
        }

    overall = max(grades, key=lambda item: _GRADE_RANK.get(item, 0))
    text = "；".join(parts) + suffix
    return {"grade": overall, "text": text}


def _prepare_frame(frame: np.ndarray) -> Image.Image:
    """增强对比度并轻微压暗背景，让黄色骨架更醒目。"""
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    lightness, a, b = cv2.split(lab)
    lightness = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8)).apply(lightness)
    enhanced = cv2.cvtColor(cv2.merge([lightness, a, b]), cv2.COLOR_LAB2BGR)
    image = Image.fromarray(cv2.cvtColor(enhanced, cv2.COLOR_BGR2RGB)).convert("RGBA")
    if image.width > MAX_WIDTH:
        ratio = MAX_WIDTH / image.width
        image = image.resize((MAX_WIDTH, int(image.height * ratio)))
    elif image.width < 800:
        # 裁剪后适当放大，便于看清骨架
        ratio = min(2.2, 800 / max(image.width, 1))
        image = image.resize((int(image.width * ratio), int(image.height * ratio)),
                             Image.LANCZOS)
    return ImageEnhance.Brightness(image).enhance(0.9)


def _crop_box(points: np.ndarray, vis: np.ndarray,
              width: int, height: int) -> Optional[tuple[int, int, int, int]]:
    """按人体包围盒裁剪画面，让游泳者在图中更大、更清晰。"""
    ids = [i for i in BODY_IDS
           if vis[i] >= DRAW_THRESHOLD and 0 <= points[i][0] <= 1 and 0 <= points[i][1] <= 1]
    if len(ids) < 6:
        return None
    xs = [points[i][0] * width for i in ids]
    ys = [points[i][1] * height for i in ids]
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    margin = max(x1 - x0, y1 - y0) * 0.45 + min(width, height) * 0.03
    x0, x1 = x0 - margin, x1 + margin
    y0, y1 = y0 - margin, y1 + margin

    # 最小裁剪范围：避免过度放大低清画面
    min_w, min_h = width * 0.45, height * 0.45
    if x1 - x0 < min_w:
        center = (x0 + x1) / 2
        x0, x1 = center - min_w / 2, center + min_w / 2
    if y1 - y0 < min_h:
        center = (y0 + y1) / 2
        y0, y1 = center - min_h / 2, center + min_h / 2

    x0 = int(max(0, min(width - 2, x0)))
    y0 = int(max(0, min(height - 2, y0)))
    x1 = int(max(x0 + 2, min(width, x1)))
    y1 = int(max(y0 + 2, min(height, y1)))
    return x0, y0, x1, y1


def _render_frame(frame: np.ndarray, points: np.ndarray, vis: np.ndarray,
                  title: str, angles: dict[str, Optional[float]]) -> np.ndarray:
    image = _prepare_frame(frame)
    width, height = image.size

    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    ok = [i for i in range(len(points))
          if vis[i] >= DRAW_THRESHOLD and points[i][0] > 0 and points[i][1] > 0]
    ok_set = set(ok)
    xy = {i: (points[i][0] * width, points[i][1] * height) for i in ok}
    action_side = angles.get("action_side")
    if action_side not in ("left", "right"):
        action_side = None
    other_side = ("right" if action_side == "left" else "left") if action_side else None
    action_near = bool(angles.get("action_near", True))
    action_ids = ((11, 13, 15) if action_side == "left" else (12, 14, 16)) if action_side else ()
    other_ids = ((11, 13, 15) if other_side == "left" else (12, 14, 16)) if other_side else ()

    def _seg(pairs) -> list[tuple[tuple[float, float], tuple[float, float]]]:
        return [(xy[a], xy[b]) for a, b in pairs if a in ok_set and b in ok_set]

    # 躯干 + 腿部（黄色）；两条手臂单独绘制，避免与腿混淆
    trunk_segments = _seg([pair for pair in BODY_CONNECTIONS if pair not in ARM_PAIR_SET])
    if 0 in ok_set and 11 in ok_set and 12 in ok_set:
        neck = (
            (points[11][0] + points[12][0]) / 2 * width,
            (points[11][1] + points[12][1]) / 2 * height,
        )
        trunk_segments.append((xy[0], neck))
    left_segments = _seg(ARM_PAIRS["left"])
    right_segments = _seg(ARM_PAIRS["right"])

    outer = max(7, width // 110)
    inner = max(4, width // 200)

    def _stroke(pairs, color, glow, width_outer, width_inner) -> None:
        for p, q in pairs:
            draw.line([p, q], fill=glow, width=width_outer + 6)
        for p, q in pairs:
            draw.line([p, q], fill=(0, 0, 0, 210), width=width_outer)
        for p, q in pairs:
            draw.line([p, q], fill=color, width=width_inner)

    # 1) 腿 / 躯干：黄色
    _stroke(trunk_segments, (255, 214, 0, 255), (255, 214, 0, 90), outer, inner)

    # 2) 另一只手臂：灰色弱化，明确“不是评价对象”
    other_segments = right_segments if other_side == "right" else left_segments
    if other_side is not None:
        _stroke(other_segments, (205, 210, 215, 235), (205, 210, 215, 60),
                max(outer - 2, 4), inner)
    # 3) 评价手臂：橙色加粗
    action_segments = right_segments if action_side == "right" else left_segments
    if action_side is not None:
        _stroke(action_segments, (255, 122, 0, 255), (255, 122, 0, 120),
                outer + 2, inner + 1)
    elif action_side is None:
        # 无法判定左右时，两条手臂仍用黄色，但比腿细
        _stroke(left_segments, (255, 214, 0, 255), (255, 214, 0, 90), outer, inner)
        _stroke(right_segments, (255, 214, 0, 255), (255, 214, 0, 90), outer, inner)

    # 身体姿态线：头 → 肩中点 → 髋中点 → 膝中点 → 踝中点，贯穿整个人体
    def mid(a: int, b: int) -> Optional[tuple[float, float]]:
        if a in ok_set and b in ok_set:
            return ((xy[a][0] + xy[b][0]) / 2, (xy[a][1] + xy[b][1]) / 2)
        return None

    neck_pt = mid(11, 12)
    hip_pt = mid(23, 24)
    knee_pt = mid(25, 26)
    ankle_pt = mid(27, 28)
    spine_points: list[tuple[float, float]] = []
    if 0 in ok_set:
        spine_points.append(xy[0])
    for point in (neck_pt, hip_pt, knee_pt, ankle_pt):
        if point is not None:
            spine_points.append(point)
    spine_segments = list(zip(spine_points[:-1], spine_points[1:]))
    for p, q in spine_segments:
        draw.line([p, q], fill=(0, 229, 255, 90), width=outer + 8)
    for p, q in spine_segments:
        draw.line([p, q], fill=(0, 0, 0, 220), width=outer)
    for p, q in spine_segments:
        draw.line([p, q], fill=(0, 229, 255, 255), width=inner)

    radius = max(4, width // 230)
    ring = max(2, width // 520)
    for point in spine_points[1:]:
        r = radius * 0.9
        draw.ellipse([point[0] - r, point[1] - r, point[0] + r, point[1] + r],
                     fill=(0, 229, 255, 255), outline=(0, 0, 0, 220), width=ring)

    for i in BODY_IDS:
        if i not in ok_set or i in action_ids:
            continue
        scale = 1.8 if i == 0 else (1.3 if i in HIGHLIGHT_JOINTS else 1.0)
        r = radius * scale
        x, y = xy[i]
        draw.ellipse([x - r, y - r, x + r, y + r],
                     fill=(255, 255, 255, 255), outline=(0, 0, 0, 220), width=ring)
        dot = r * 0.45
        # 另一只手臂的关节点用灰色，与评价手臂拉开区分
        draw.ellipse([x - dot, y - dot, x + dot, y + dot],
                     fill=(150, 155, 160, 255) if i in other_ids else (255, 214, 0, 255))

    # 评价手臂关节点：橙色描边
    if action_side is not None:
        for i in action_ids:
            if i not in ok_set:
                continue
            x, y = xy[i]
            r = radius * 1.45
            draw.ellipse([x - r, y - r, x + r, y + r],
                         fill=(255, 255, 255, 255), outline=(255, 122, 0, 255),
                         width=ring * 2)
            dot = r * 0.42
            draw.ellipse([x - dot, y - dot, x + dot, y + dot], fill=(255, 122, 0, 255))

    # 在手腕处直接标注“左手 / 右手”，让人一眼看出评价的是哪只手
    font_hand = _load_font(max(18, width // 52))
    wrist_labels: list[tuple[int, str, tuple[int, int, int, int], bool]] = []
    if action_side is not None:
        wrist_labels.append((
            15 if action_side == "left" else 16,
            "左手" if action_side == "left" else "右手",
            (255, 122, 0, 255),
            False,
        ))
        wrist_labels.append((
            15 if other_side == "left" else 16,
            "左手" if other_side == "left" else "右手",
            (205, 210, 215, 255),
            True,
        ))
    for point_id, label, color, above in wrist_labels:
        if point_id not in ok_set:
            continue
        x, y = xy[point_id]
        bbox = draw.textbbox((0, 0), label, font=font_hand)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        lx = x - tw / 2
        # 评价手臂标签在下、另一手臂在上，避免两腕重叠时文字粘连
        ly = y - radius * 3.6 - th if above else y + radius * 1.8
        draw.rounded_rectangle([lx - 5, ly - 3, lx + tw + 5, ly + th + 5],
                               radius=6, fill=(8, 18, 28, 200))
        draw.text((lx, ly), label, font=font_hand, fill=color)


    # 肘关节角度直接标在关节旁，便于对照评价
    font_small = _load_font(max(16, width // 58))
    for point_id, key, side_key in ((13, "left_elbow", "left"),
                                    (14, "right_elbow", "right")):
        value = angles.get(key)
        if value is None or point_id not in ok_set:
            continue
        x, y = xy[point_id]
        label = f"{value:.0f}°"
        bbox = draw.textbbox((0, 0), label, font=font_small)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        lx = x + radius * 1.6
        ly = y - radius * 3.2 if side_key == "left" else y + radius * 1.2
        is_action = side_key == action_side
        draw.rounded_rectangle(
            [lx - 4, ly - 3, lx + tw + 6, ly + th + 5],
            radius=5, fill=(8, 18, 28, 190),
        )
        draw.text((lx, ly), label, font=font_small,
                  fill=(255, 150, 60, 255) if is_action else (210, 214, 218, 255))

    parts = [title]
    if action_side is not None:
        hand = "左手" if action_side == "left" else "右手"
        parts.append("评价手臂 " + hand + ("（近侧）" if action_near else "（远侧）"))
        action_elbow = (angles.get("left_elbow") if action_side == "left"
                        else angles.get("right_elbow"))
        other_elbow = (angles.get("right_elbow") if action_side == "left"
                       else angles.get("left_elbow"))
        if action_elbow is not None:
            parts.append(f"肘 {round(action_elbow)}°")
        if other_elbow is not None:
            parts.append(f"另一手肘 {round(other_elbow)}°")
    else:
        if angles.get("left_elbow") is not None:
            parts.append(f"左肘 {round(angles['left_elbow'])}°")
        if angles.get("right_elbow") is not None:
            parts.append(f"右肘 {round(angles['right_elbow'])}°")
    if angles.get("torso") is not None:
        parts.append(f"躯干 {round(angles['torso'])}°")
    text = " · ".join(parts)
    font = _load_font(max(20, width // 46))
    bbox = draw.textbbox((0, 0), text, font=font)
    pad = max(10, width // 110)
    draw.rounded_rectangle(
        [pad, pad, pad + (bbox[2] - bbox[0]) + pad * 2, pad + (bbox[3] - bbox[1]) + pad * 2],
        radius=8, fill=(8, 18, 28, 195),
    )
    draw.text((pad * 2, pad * 1.6), text, font=font, fill=(255, 224, 120, 255))

    legend = "橙线：评价手臂   灰线：另一手臂   黄线：腿/躯干   青线：身体姿态线"
    font_legend = _load_font(max(14, width // 76))
    lb = draw.textbbox((0, 0), legend, font=font_legend)
    lw, lh = lb[2] - lb[0], lb[3] - lb[1]
    lx, ly = pad, height - lh - pad * 2
    draw.rounded_rectangle([lx - 4, ly - 4, lx + lw + pad, ly + lh + pad],
                           radius=6, fill=(8, 18, 28, 180))
    draw.text((lx + 2, ly), legend, font=font_legend, fill=(220, 240, 255, 255))

    return cv2.cvtColor(np.array(Image.alpha_composite(image, overlay).convert("RGB")),
                        cv2.COLOR_RGB2BGR)


def _read_video_frame(cap: cv2.VideoCapture, times: np.ndarray,
                      frame_indices: Optional[np.ndarray], idx: int):
    """优先按采样帧号取帧，缺失时退回按时间点 seek。"""
    if frame_indices is not None and len(frame_indices) > idx:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(frame_indices[idx]))
        ok, frame = cap.read()
        if ok:
            return frame
    cap.set(cv2.CAP_PROP_POS_MSEC, float(times[idx]) * 1000)
    ok, frame = cap.read()
    return frame if ok else None


def _crop_frame(frame: np.ndarray, points: np.ndarray, vis: np.ndarray,
                width: int, height: int) -> tuple[np.ndarray, np.ndarray]:
    box = _crop_box(points, vis, width, height)
    if not box:
        return frame, points
    x0, y0, x1, y1 = box
    crop = frame[y0:y1, x0:x1]
    crop_points = points.copy()
    crop_points[:, 0] = (points[:, 0] * width - x0) / (x1 - x0)
    crop_points[:, 1] = (points[:, 1] * height - y0) / (y1 - y0)
    return crop, crop_points


def _angles_for(points: np.ndarray, vis: np.ndarray, idx: int,
                width: int, height: int,
                feature: Optional[dict[str, Any]]) -> dict[str, Optional[float]]:
    return {
        "left_elbow": _angle(points[idx], vis[idx], 11, 13, 15, width, height),
        "right_elbow": _angle(points[idx], vis[idx], 12, 14, 16, width, height),
        "torso": _torso_angle(points[idx], vis[idx], width, height),
        "head_dev": feature.get("head_dev") if feature else None,
    }


def _round_angles(angles: dict[str, Any]) -> dict[str, Any]:
    """角度取整，但保留动作臂方向、近远侧与置信度（0–1）的精度。"""
    rounded: dict[str, Any] = {}
    for key, value in angles.items():
        if key == "action_near":
            rounded[key] = bool(value) if value is not None else None
        elif key == "action_confidence":
            rounded[key] = round(float(value), 2) if value is not None else None
        elif isinstance(value, bool):
            rounded[key] = value
        elif isinstance(value, (int, float)):
            rounded[key] = round(value)
        else:
            rounded[key] = value
    return rounded


def render_template_keyframe(video_path: str, landmarks_path: str, timestamp: float,
                             title: str, out_path: Path,
                             phase: Optional[str] = None) -> dict[str, Any]:
    """按标准视频时间点渲染一张带骨架/姿态线/角度的标准动作图。"""
    data = np.load(landmarks_path, allow_pickle=False)
    points = np.nan_to_num(np.asarray(data["points"], dtype=np.float64), nan=0.0)
    vis = np.asarray(data["visibility"], dtype=np.float64)
    times = np.asarray(data["times"], dtype=np.float64)
    frame_indices = (np.asarray(data["frame_indices"], dtype=np.int64)
                     if "frame_indices" in data else None)

    idx = int(np.argmin(np.abs(times - float(timestamp))))
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError("无法读取视频")
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    try:
        frame = _read_video_frame(cap, times, frame_indices, idx)
    finally:
        cap.release()
    if frame is None:
        raise RuntimeError("无法读取该时间点的视频帧")

    scale = _reference_scale(points, vis, width, height, range(len(times)))
    feature = _frame_feature(points[idx], vis[idx], width, height, scale)
    phase_title = PHASE_TITLES.get(phase or "", title.split(" · ")[0])
    action = _select_action_arm(feature, phase_title)
    angles = _angles_for(points, vis, idx, width, height, feature)
    if action:
        angles["action_side"] = action["side"]
        angles["action_confidence"] = round(action["confidence"], 2)
        angles["action_near"] = bool(action.get("near", True))
    frame_in, crop_points = _crop_frame(frame, points[idx], vis[idx], width, height)
    rendered = _render_frame(frame_in, crop_points, vis[idx], title, angles)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_path), rendered, [cv2.IMWRITE_JPEG_QUALITY, 92])

    rounded = _round_angles(angles)
    return {
        "timestamp_sec": round(float(times[idx]), 3),
        "frame_index": (int(frame_indices[idx])
                        if frame_indices is not None and len(frame_indices) > idx else None),
        "angles": rounded,
        "feature": feature,
    }


def render_keyframes(video_path: str, landmarks_path: str, run_id: str,
                     out_dir: Path, stroke: str = "MIXED",
                     references: Optional[dict[str, dict[str, Any]]] = None,
                     reference_signature: Optional[str] = None) -> list[dict[str, Any]]:
    meta_file = out_dir / "meta.json"
    if meta_file.exists():
        try:
            cached = json.loads(meta_file.read_text(encoding="utf-8"))
            items = cached.get("items") if isinstance(cached, dict) else None
            if (isinstance(cached, dict) and cached.get("version") == CACHE_VERSION
                    and cached.get("stroke") == stroke
                    and cached.get("reference_signature") == reference_signature
                    and items
                    and all((out_dir / Path(item["url"]).name).exists() for item in items)):
                return items
        except (json.JSONDecodeError, OSError, KeyError, AttributeError):
            pass

    data = np.load(landmarks_path, allow_pickle=False)
    points = np.nan_to_num(np.asarray(data["points"], dtype=np.float64), nan=0.0)
    vis = np.asarray(data["visibility"], dtype=np.float64)
    times = np.asarray(data["times"], dtype=np.float64)
    frame_indices = (np.asarray(data["frame_indices"], dtype=np.int64)
                     if "frame_indices" in data else None)

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError("无法读取视频")
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

    reference_features: dict[str, dict[str, Any]] = {}
    for phase, group in (references or {}).items():
        correct = (group or {}).get("correct")
        if isinstance(correct, dict) and isinstance(correct.get("feature"), dict):
            reference = dict(correct["feature"])
            # 记录标准帧的动作臂，匹配时锁定同一侧，避免左右手串位
            ref_side = (correct.get("angles") or {}).get("action_side")
            if ref_side in ("left", "right"):
                reference["action_side"] = ref_side
            reference_features[phase] = reference

    moments = _select_moments(points, vis, times, width or 1, height or 1,
                              stroke, reference_features)
    if not moments:
        cap.release()
        return []

    scale = _reference_scale(points, vis, width or 1, height or 1, range(len(times)))
    out_dir.mkdir(parents=True, exist_ok=True)
    items: list[dict[str, Any]] = []
    for order, moment in enumerate(moments, start=1):
        idx = moment["index"]
        frame = _read_video_frame(cap, times, frame_indices, idx)
        if frame is None:
            continue
        feature = _frame_feature(points[idx], vis[idx], width, height, scale)
        action = _select_action_arm(feature, moment["title"])
        angles = _angles_for(points, vis, idx, width, height, feature)
        if action:
            angles["action_side"] = action["side"]
            angles["action_confidence"] = round(action["confidence"], 2)
            angles["action_near"] = bool(action.get("near", True))
        rounded = _round_angles(angles)
        frame_in, crop_points = _crop_frame(frame, points[idx], vis[idx], width, height)
        rendered = _render_frame(frame_in, crop_points, vis[idx], moment["title"], angles)
        fname = f"key_{order}.jpg"
        cv2.imwrite(str(out_dir / fname), rendered, [cv2.IMWRITE_JPEG_QUALITY, 92])

        group = (references or {}).get(moment["phase"]) or {}
        reference = group.get("correct")
        wrong = group.get("wrong")
        items.append({
            "url": f"/files/uploads/keyframes/{run_id}/{fname}",
            "phase": moment["phase"],
            "title": moment["title"],
            "time": round(float(times[idx]), 2),
            "angles": rounded,
            "evaluation": _evaluate(stroke, moment["title"], angles, reference,
                                    feature, action),
            "reference": reference,
            "wrong_reference": wrong,
        })
    cap.release()

    meta_file.write_text(
        json.dumps({"version": CACHE_VERSION, "stroke": stroke,
                    "reference_signature": reference_signature, "items": items},
                   ensure_ascii=False),
        encoding="utf-8",
    )
    return items
