"""游泳专项指标。坐标系：宽高比校正后的归一化坐标。"""

from __future__ import annotations

from typing import Dict

import numpy as np

from ..config import LM, VIS_THRESHOLD
from ..pose.extractor import PoseSequence
from .geometry import angle_at, nanmean, nanpercentile, smooth


ARMS = {
    "left": (LM["left_shoulder"], LM["left_elbow"], LM["left_wrist"]),
    "right": (LM["right_shoulder"], LM["right_elbow"], LM["right_wrist"]),
}


def frame_series(seq: PoseSequence) -> Dict:
    P = seq.points_aspect()
    V = seq.visibility
    ok = V > VIS_THRESHOLD

    l_sh, r_sh = P[:, LM["left_shoulder"]], P[:, LM["right_shoulder"]]
    l_hip, r_hip = P[:, LM["left_hip"]], P[:, LM["right_hip"]]
    mid_sh = (l_sh + r_sh) / 2.0
    mid_hip = (l_hip + r_hip) / 2.0
    tvec = mid_hip - mid_sh
    tlen = np.linalg.norm(tvec, axis=-1)
    tdir = tvec / np.maximum(tlen[:, None], 1e-9)

    side_ref = r_sh - l_sh
    lat = np.stack([-tdir[:, 1], tdir[:, 0]], axis=-1)
    flip = np.where(np.sum(side_ref * lat, axis=-1) < 0, -1.0, 1.0)
    lat = lat * flip[:, None]

    sh_width = np.linalg.norm(side_ref, axis=-1)
    body_ok = (ok[:, 11] & ok[:, 12] & ok[:, 23] & ok[:, 24] &
               np.isfinite(tlen) & (tlen > 1e-6))

    arms = {}
    for side, (i_sh, i_el, i_wr) in ARMS.items():
        sh, el, wr = P[:, i_sh], P[:, i_el], P[:, i_wr]
        vis = ok[:, i_sh] & ok[:, i_el] & ok[:, i_wr] & body_ok
        elbow_angle = angle_at(sh, el, wr)
        rel = wr - mid_sh
        t_along = np.sum(rel * tdir, axis=-1) / np.maximum(tlen, 1e-9)
        lateral = np.sum(rel * lat, axis=-1) / np.maximum(sh_width, 1e-9)
        ab = wr - sh
        arm_len = np.maximum(np.linalg.norm(ab, axis=-1), 1e-9)
        elbow_lag = (el[:, 1] - sh[:, 1]) / arm_len   # 肘相对肩 y 的下降量（正值=拖肘）
        arms[side] = {
            "elbow_angle": np.where(vis, elbow_angle, np.nan),
            "t_along": np.where(vis, t_along, np.nan),
            "lateral": np.where(vis, lateral, np.nan),
            "elbow_lag": np.where(vis, elbow_lag, np.nan),
            "valid": vis,
        }

    ankle_mid = (P[:, LM["left_ankle"]] + P[:, LM["right_ankle"]]) / 2.0
    kick_range = (np.nanmax(ankle_mid[:, 1]) - np.nanmin(ankle_mid[:, 1])) if len(seq) else 0.0

    hip_angle = angle_at(mid_sh, mid_hip, ankle_mid)
    knee_l = angle_at(l_hip, P[:, LM["left_knee"]], P[:, LM["left_ankle"]])
    knee_r = angle_at(r_hip, P[:, LM["right_knee"]], P[:, LM["right_ankle"]])
    head_angle = angle_at(P[:, LM["nose"]], mid_sh, mid_hip)
    roll = np.degrees(np.arctan2(side_ref[:, 1], side_ref[:, 0]))
    roll = np.abs(((roll + 90) % 180) - 90)

    return {
        "arms": arms,
        "hip_angle": np.where(ok[:, 25] & ok[:, 26] & body_ok, hip_angle, np.nan),
        "knee_angle_l": knee_l,
        "knee_angle_r": knee_r,
        "head_angle": head_angle,
        "roll_deg": roll,
        "kick_range_ratio": float(kick_range / max(np.nanmedian(tlen), 1e-9)),
        "body_ok": body_ok,
    }


def summarize(seq: PoseSequence, series: Dict | None = None) -> Dict[str, float | None]:
    s = series or frame_series(seq)
    n = len(seq)
    eff_fps = n / seq.duration if seq.duration > 0 else seq.fps

    arm_valid = np.zeros(n, dtype=bool)
    for side in ("left", "right"):
        arm_valid |= s["arms"][side]["valid"]
    valid_ratio = float(arm_valid.mean()) if n else 0.0

    catch_vals, pull_vals = [], []
    for side in ("left", "right"):
        a = s["arms"][side]
        t = a["t_along"]
        v = a["elbow_angle"]
        m_catch = np.isfinite(t) & np.isfinite(v) & (t >= -1.05) & (t <= -0.10)
        m_pull  = np.isfinite(t) & np.isfinite(v) & (t >=  0.10) & (t <=  1.20)
        catch_vals.append(v[m_catch]); pull_vals.append(v[m_pull])

    catch_arr = np.concatenate(catch_vals) if catch_vals else np.array([])
    pull_arr  = np.concatenate(pull_vals)  if pull_vals  else np.array([])
    all_elbow = np.concatenate([
        s["arms"][k]["elbow_angle"][np.isfinite(s["arms"][k]["elbow_angle"])]
        for k in ("left", "right")
    ])

    lag_vals = []
    lat_vals = []
    for side in ("left", "right"):
        a = s["arms"][side]
        t = a["t_along"]
        m = np.isfinite(t) & (t >= 0.10) & (t <= 1.20) & np.isfinite(a["elbow_lag"])
        lag_vals.append(a["elbow_lag"][m])
        lat_vals.append(a["lateral"][np.isfinite(a["lateral"])])
    lag_arr = np.concatenate(lag_vals) if lag_vals else np.array([])
    lat_arr = np.concatenate(lat_vals) if lat_vals else np.array([])
    cross_amount = np.maximum(0.0, -lat_arr) if lat_arr.size else np.array([])

    strokes = 0
    cycle_list: list[float] = []
    for side in ("left", "right"):
        t = smooth(s["arms"][side]["t_along"], 5)
        rising = (t[1:] > 0.30) & (t[:-1] <= 0.30)
        idxs = np.where(rising)[0] + 1
        strokes += len(idxs)
        if len(idxs) > 1:
            cycle_list.append(float(np.median(np.diff(idxs)) / eff_fps))
    duration = max(seq.duration, 1e-6)
    stroke_rate = strokes / duration * 60.0 if strokes else 0.0

    la = s["arms"]["left"]["elbow_angle"]
    ra = s["arms"]["right"]["elbow_angle"]
    both = np.isfinite(la) & np.isfinite(ra)
    asym = float(np.nanmean(np.abs(la[both] - ra[both]))) if both.any() else float("nan")

    metrics = {
        "frames": float(n),
        "duration_s": float(duration),
        "valid_ratio": valid_ratio,
        "stroke_count": float(strokes),
        "stroke_rate_spm": float(stroke_rate),
        "cycle_s": float(np.median(cycle_list)) if cycle_list else None,
        "elbow_angle_catch_mean": nanmean(catch_arr),
        "elbow_angle_catch_p50": nanpercentile(catch_arr, 50),
        "elbow_angle_pull_mean": nanmean(pull_arr),
        "elbow_angle_p25": nanpercentile(all_elbow, 25),
        "elbow_angle_min": float(np.nanmin(all_elbow)) if all_elbow.size else None,
        "elbow_lag_p90": nanpercentile(lag_arr, 90),
        "midline_cross_max": float(np.max(cross_amount)) if cross_amount.size else 0.0,
        "midline_cross_mean": nanmean(cross_amount),
        "hip_angle_p50": nanpercentile(s["hip_angle"], 50),
        "knee_angle_p50": nanpercentile(
            np.concatenate([s["knee_angle_l"][np.isfinite(s["knee_angle_l"])],
                            s["knee_angle_r"][np.isfinite(s["knee_angle_r"])]]), 50),
        "head_angle_p50": nanpercentile(s["head_angle"], 50),
        "shoulder_roll_p90": nanpercentile(s["roll_deg"], 90),
        "kick_range_ratio": s["kick_range_ratio"],
        "arm_asym_deg": asym,
    }
    return {k: (None if (isinstance(v, float) and not np.isfinite(v)) else float(v) if isinstance(v, (int, float)) else v)
            for k, v in metrics.items()}


METRIC_META: Dict[str, tuple] = {
    "stroke_rate_spm": ("划频", "次/分", "每分钟完整划水次数"),
    "cycle_s": ("单臂周期", "秒", "同一只手两次入水的时间间隔"),
    "stroke_count": ("识别划水次数", "次", ""),
    "elbow_angle_catch_mean": ("抱水肘角", "°", "抱水阶段肘关节平均角度，越小越高肘"),
    "elbow_angle_catch_p50": ("抱水肘角中位数", "°", ""),
    "elbow_angle_pull_mean": ("拉水肘角", "°", "拉水推水阶段平均肘角"),
    "elbow_angle_p25": ("肘角 P25", "°", "下四分位，直臂划水时偏大"),
    "elbow_angle_min": ("最小肘角", "°", "最弯的肘角，反映高肘能力"),
    "elbow_lag_p90": ("拖肘指数", "倍臂长", "肘低于手-肩连线的程度，正值越大越拖肘"),
    "midline_cross_max": ("过中线幅度", "倍肩宽", "手越过身体中线的最大值"),
    "midline_cross_mean": ("过中线均值", "倍肩宽", ""),
    "hip_angle_p50": ("身体流线角", "°", "肩-髋-踝夹角，180° 为完全流线"),
    "knee_angle_p50": ("膝关节角度", "°", "越小说明屈膝勾腿越明显"),
    "head_angle_p50": ("头部夹角", "°", "鼻尖-肩-髋夹角，反映抬头/低头"),
    "shoulder_roll_p90": ("肩线滚转角", "°", "躯干绕纵轴转动幅度（受机位影响）"),
    "kick_range_ratio": ("打腿幅度", "倍躯干长", "踝关节上下运动总幅度"),
    "arm_asym_deg": ("左右不对称度", "°", "左右肘角差的平均值"),
    "frames": ("分析帧数", "帧", ""),
    "duration_s": ("分析时长", "秒", ""),
    "valid_ratio": ("有效帧占比", "", "骨架识别成功率，过低需重拍"),
}
