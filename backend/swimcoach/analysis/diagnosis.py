"""诊断规则引擎：可解释的阈值规则 + 教练话术模板。"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from .standards import get_targets


SEVERITY_WEIGHT = {"高": 16, "中": 8, "低": 3}
SEVERITY_ORDER = {"高": 0, "中": 1, "低": 2}

# 有效帧占比低于此值时，指标波动过大，不输出评分与技术结论。
QUALITY_MIN_VALID = 0.60
# 仅提示数据采集问题，不计入动作评分。
QUALITY_FINDING_IDS = {"data_quality", "no_stroke"}


ISSUES: List[Dict] = [
    {
        "id": "straight_arm",
        "metrics": ["elbow_angle_pull_mean", "elbow_angle_p25"],
        "title": "直臂划水，缺少高肘抱水",
        "why": "肘关节伸直拉水=支点落在肩关节上，肩袖被反复挤压易肩疼；前臂没参与对水，推进效率偏低。",
        "fix": "入水后先屈肘立起（肘高于手），用整条前臂+手掌对水再向后推到大腿。",
        "drills": [
            "单臂分解划手 4×25m（一手前伸，另一手只做高肘抱水与推水）",
            "指尖拖水 4×25m（入水后指尖拖到肩下方，逼出高肘）",
            "划水掌 2×25m（感受前臂对水）",
        ],
        "cues": ["肘高、手低", "抱水像抱住一个大球"],
    },
    {
        "id": "dropped_elbow",
        "metrics": ["elbow_lag_p90"],
        "title": "划水拖肘（先掉肘再拉手）",
        "why": "肘部沉到手腕下方才发力=把水往下压而不是往后推，划水路线被缩短，肩内旋负荷增加。",
        "fix": "先立肘、再后拉；划水前半程让肘保持在手的前上方。",
        "drills": ["陆上弹力带高肘下拉 3×12（慢速离心）", "侧身单臂划水 4×25m"],
        "cues": ["肘先走，手跟上"],
    },
    {
        "id": "midline_cross",
        "metrics": ["midline_cross_max", "midline_cross_mean"],
        "title": "划手过中线",
        "why": "手越过身体纵轴=肩关节被推到内旋极限（肩痛常见诱因），同时左右摆动破坏直线。",
        "fix": "入水点落在肩关节延长线上，推水结束在大腿外侧而非肚子下面。",
        "drills": ["窄入水定点 4×25m（泳道线做参照）", "贴大腿推水 4×25m"],
        "cues": ["入水落在肩线", "推到大腿边"],
    },
    {
        "id": "body_line",
        "metrics": ["hip_angle_p50"],
        "title": "身体不成流线 / 髋部下沉",
        "why": "髋部低于肩踝=正面迎水面积变大，阻力成倍增加。",
        "fix": "收紧核心、压胸低头看池底，身体像一根浮木。",
        "drills": ["超人漂浮 6×15m", "侧身打腿 6×25m", "扶板打腿 4×25m"],
        "cues": ["屁股夹紧", "身体像一支箭"],
    },
    {
        "id": "knee_bend",
        "metrics": ["knee_angle_p50"],
        "title": "打腿屈膝 / 勾脚蹬水",
        "why": "膝盖弯曲后小腿向前踢=反向阻力而不是推进力。",
        "fix": "打腿从髋部发力，膝盖几乎伸直，脚背绷直做鞭状下压。",
        "drills": ["扶板直腿打腿 6×25m", "脚蹼打腿 4×25m", "垂直打腿 3×20s"],
        "cues": ["从髋发力", "脚背绷直"],
    },
    {
        "id": "asymmetry",
        "metrics": ["arm_asym_deg"],
        "title": "左右划手明显不对称",
        "why": "一侧划水更直/更短/更慢=偏航、单侧肩过度使用。",
        "fix": "先单臂分解把弱侧练出来，再回到完整配合。",
        "drills": ["弱侧单臂划水 6×25m", "3-6-3 节奏练习 4×50m"],
        "cues": ["左右一样长", "弱侧多练一组"],
    },
    {
        "id": "tempo",
        "metrics": ["stroke_rate_spm"],
        "title": "划频节奏异常",
        "why": "过快=抢节奏/划幅变短/抱水不实；过慢=停顿久。",
        "fix": "节拍器定目标节奏+保证每一划抱实推完。",
        "drills": ["节拍器训练 4×50m", "计数游 4×50m"],
        "cues": ["抱实、推完", "节奏稳定不抢"],
    },
    {
        "id": "roll",
        "metrics": ["shoulder_roll_p90"],
        "title": "躯干滚转幅度异常",
        "why": "滚转不足=肩硬拉水；滚转过度=左右摇摆。",
        "fix": "以髋部为轴带动肩转，头部保持稳定。",
        "drills": ["6-3-6 滚转练习 4×50m", "侧身打腿 4×25m"],
        "cues": ["肩髋一起转", "头像放在枕头上不动"],
    },
    {
        "id": "head",
        "metrics": ["head_angle_p50"],
        "title": "头部位置偏离",
        "why": "抬头=髋下沉；低头太深=换气/视线困难。",
        "fix": "颈后平直，眼睛看池底前下方，换气时绕纵轴转头。",
        "drills": ["呼吸管自由泳 4×25m", "单侧换气定位练习 4×25m"],
        "cues": ["下巴微收", "只转头不抬头"],
    },
]

DATA_QUALITY = {
    "id": "data_quality",
    "metrics": ["valid_ratio"],
    "title": "骨架识别率偏低，建议重拍",
    "why": "画面中人体关键点识别不稳定，指标可信度受影响。",
    "fix": "正面/侧面全身入画、光线充足、避免水面反光遮挡、镜头水平。",
    "drills": [],
    "cues": [],
}

NO_STROKE = {
    "id": "no_stroke",
    "metrics": ["stroke_count"],
    "title": "未识别到完整划水周期",
    "why": "没有检测到一次完整划手往返，划频与节奏类指标不可用，不能据此判断节奏好坏。",
    "fix": "拍摄时保证完整划水周期进入画面，避免只拍局部或人物过小。",
    "drills": [],
    "cues": [],
}


def _fmt(v: float) -> str:
    if v is None:
        return "—"
    if abs(v) >= 100:
        return f"{v:.0f}"
    if abs(v) >= 10:
        return f"{v:.1f}"
    return f"{v:.2f}"


def _severity(value: float, lo: Optional[float], hi: Optional[float]) -> str:
    span = None
    if lo is not None and hi is not None:
        span = max(hi - lo, 1e-6)
    elif hi is not None:
        span = max(abs(hi), 1e-6)
    elif lo is not None:
        span = max(abs(lo), 1e-6)
    else:
        return "低"
    if hi is not None and value > hi:
        r = (value - hi) / span
    elif lo is not None and value < lo:
        r = (lo - value) / span
    else:
        return "低"
    if r >= 0.45:
        return "高"
    if r >= 0.18:
        return "中"
    return "低"


def evaluate(metrics: Dict[str, Optional[float]], sex: str, stroke: str) -> Dict:
    targets = get_targets(stroke, sex)
    valid = metrics.get("valid_ratio")
    stroke_count = metrics.get("stroke_count") or 0

    # 有效帧不足：指标来自极少数帧，任何技术结论都不成立，只返回数据质量提示。
    if valid is not None and valid < QUALITY_MIN_VALID:
        finding = {
            **{k: DATA_QUALITY[k] for k in ("id", "title", "why", "fix")},
            "severity": "低",
            "evidence": f"有效帧占比 {valid * 100:.0f}%（最低要求 ≥{QUALITY_MIN_VALID * 100:.0f}%）",
            "drills": [],
            "cues": [],
            "metrics": [],
        }
        return {
            "findings": [finding],
            "score": None,
            "summary": (
                f"本次有效帧占比仅 {valid * 100:.0f}%，低于 {QUALITY_MIN_VALID * 100:.0f}% 的最低要求，"
                "数据不足以判断动作质量，未生成评分。请按提示重拍后再分析。"
            ),
            "targets": targets,
        }

    findings: List[Dict] = []

    for issue in ISSUES:
        # 没识别到完整划水周期时，划频恒为 0，避免误判成节奏异常。
        if issue["id"] == "tempo" and stroke_count <= 0:
            continue
        hits = []
        worst = "低"
        for key in issue["metrics"]:
            v = metrics.get(key)
            if v is None:
                continue
            tgt = targets.get(key)
            if tgt is None:
                continue
            lo, hi = tgt
            sev = _severity(v, lo, hi)
            if sev == "低":
                continue
            hits.append({
                "metric": key,
                "value": v,
                "target": [lo, hi],
                "severity": sev,
            })
            if SEVERITY_ORDER[sev] < SEVERITY_ORDER[worst]:
                worst = sev
        if hits:
            evid = []
            for h in hits:
                lo, hi = h["target"]
                lo_s = f"≥{_fmt(lo)}" if lo is not None else ""
                hi_s = f"≤{_fmt(hi)}" if hi is not None else ""
                evid.append(f"{h['value']:.2f} (标准 {lo_s} / {hi_s})")
            findings.append({
                "id": issue["id"],
                "title": issue["title"],
                "severity": worst,
                "evidence": "；".join(evid),
                "why": issue["why"],
                "fix": issue["fix"],
                "drills": list(issue["drills"]),
                "cues": list(issue["cues"]),
                "metrics": hits,
            })

    if stroke_count <= 0:
        findings.append({
            "id": NO_STROKE["id"],
            "title": NO_STROKE["title"],
            "severity": "低",
            "evidence": f"识别划水 {int(stroke_count)} 次，划频与节奏类指标不可用",
            "why": NO_STROKE["why"],
            "fix": NO_STROKE["fix"],
            "drills": [], "cues": [], "metrics": [],
        })

    findings.sort(key=lambda f: (SEVERITY_ORDER.get(f["severity"], 3), f["id"]))
    real_findings = [f for f in findings if f["id"] not in QUALITY_FINDING_IDS]
    penalty = sum(SEVERITY_WEIGHT[f["severity"]] for f in real_findings)
    score = int(max(35, min(100, 100 - penalty)))

    if real_findings:
        top = real_findings[0]
        summary = (
            f"本次共识别 {len(real_findings)} 项待改进，"
            f"最需要优先解决的是「{top['title']}」：{top['evidence']}。{top['fix']}"
        )
    else:
        summary = "本次分析未发现明显的结构性错误，动作框架稳定。"

    return {
        "findings": findings,
        "score": score,
        "summary": summary,
        "targets": targets,
    }


def training_plan(findings: List[Dict], sessions: int = 4) -> List[Dict]:
    plan = []
    for f in findings:
        if not f.get("drills"):
            continue
        plan.append({
            "focus": f["title"],
            "severity": f["severity"],
            "cues": f.get("cues", []),
            "drills": f["drills"],
        })
    if not plan:
        plan.append({
            "focus": "保持与巩固",
            "severity": "低",
            "cues": ["保持流线", "稳住节奏"],
            "drills": ["技术游 4×50m", "完整配合 4×100m"],
        })
    return plan[:sessions]
