"""PDF 体检报告生成（ReportLab，无外部依赖）。"""

from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from PIL import Image
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.core.config import get_settings
from app.db.models import AnalysisRun, Student


def _register_font() -> str:
    """注册中文字体；Windows 下优先用系统 SimHei，否则用默认 Helvetica。"""
    candidates = [
        "C:/Windows/Fonts/simhei.ttf",
        "C:/Windows/Fonts/simsun.ttc",
        "/usr/share/fonts/truetype/arphic/ukai.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ]
    for p in candidates:
        if Path(p).exists():
            try:
                pdfmetrics.registerFont(TTFont("CN", p))
                return "CN"
            except Exception:
                continue
    return "Helvetica"


_SEVERITY_COLOR = {
    "高": colors.HexColor("#d32f2f"),
    "中": colors.HexColor("#f57c00"),
    "低": colors.HexColor("#388e3c"),
}


def _draw_radar(metrics: dict, targets: dict) -> Image.Image:
    """画一个 0-100 分的简化雷达图（Pillow 原生画）。为每个指标算一个百分位得分。"""
    # 先算每个指标的"相对完成度"
    scores = []
    labels = []
    for key, (lo, hi) in targets.items():
        v = metrics.get(key)
        if v is None:
            continue
        # 归一化到 0~100：区间内 = 100，偏得越多分越低
        if lo is not None and hi is not None:
            span = max(hi - lo, 1e-6)
            center = (lo + hi) / 2
            off = max(0, abs(v - center) - span / 2)
            score = max(0, 100 - off / span * 200)
        elif hi is not None:
            # 低好型
            score = max(0, min(100, (hi - v) / max(hi, 1e-6) * 100 + 50)) if v <= hi else 0
        elif lo is not None:
            # 高好型
            score = max(0, min(100, (v - lo) / max(lo, 1e-6) * 100 + 50)) if v >= lo else 0
        else:
            continue
        scores.append(max(0, min(100, score)))
        labels.append(key)
    if not scores:
        scores = [50]
        labels = ["整体"]
    n = len(scores)
    size = 400
    img = Image.new("RGB", (size, size), "white")
    import math
    cx, cy = size // 2, size // 2
    r = size // 2 - 40
    # 网格
    from PIL import ImageDraw
    draw = ImageDraw.Draw(img)
    for ring in (0.25, 0.5, 0.75, 1.0):
        draw.ellipse([cx - r * ring, cy - r * ring, cx + r * ring, cy + r * ring],
                     outline="#c7c7c7", width=1)
    # 轴
    poly = []
    for i, s in enumerate(scores):
        ang = -math.pi / 2 + 2 * math.pi * i / n
        rr = r * (s / 100.0)
        x = cx + rr * math.cos(ang)
        y = cy + rr * math.sin(ang)
        poly.append((x, y))
        draw.ellipse([x - 4, y - 4, x + 4, y + 4], fill="#1565c0")
        # 轴标签
        tx = cx + (r + 20) * math.cos(ang)
        ty = cy + (r + 20) * math.sin(ang)
        draw.text((tx - 20, ty - 10), labels[i][:8], fill="#333")
    if len(poly) > 2:
        from PIL import ImageDraw
        draw = ImageDraw.Draw(img)
        draw.polygon(poly, outline="#1565c0", fill=None, width=2)
    return img


def build_report(run: AnalysisRun, student: Student, coach_name: str,
                 compare_frames: Optional[List[Image.Image]] = None) -> Optional[Path]:
    s = get_settings()
    target = s.reports_path / f"run_{run.id}.pdf"

    if not run.metrics_json:
        return None

    font = _register_font()
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontName=font, fontSize=20,
                        textColor=colors.HexColor("#0d47a1"), spaceAfter=12)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontName=font, fontSize=14,
                        textColor=colors.HexColor("#1565c0"), spaceAfter=8)
    h3 = ParagraphStyle("h3", parent=styles["Heading3"], fontName=font, fontSize=12,
                        textColor=colors.HexColor("#2e7d32"), spaceAfter=6)
    body = ParagraphStyle("body", parent=styles["Normal"], fontName=font, fontSize=10.5,
                          leading=15)

    doc = SimpleDocTemplate(str(target), pagesize=A4,
                            leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=2 * cm, bottomMargin=2 * cm)
    story = []

    # 封面
    story.append(Paragraph("🏊 游泳动作体检报告", h1))
    meta = [
        ["学员", student.name],
        ["教练", coach_name],
        ["泳姿", run.stroke.value if hasattr(run.stroke, "value") else run.stroke],
        ["性别", run.sex],
        ["日期", datetime.utcnow().strftime("%Y-%m-%d %H:%M")],
        ["综合评分", f"⭐ {run.score} / 100" if run.score is not None else "数据不足，未评分"],
    ]
    story.append(Table(meta, colWidths=[3 * cm, 12 * cm],
                       style=TableStyle([
                           ("FONTNAME", (0, 0), (-1, -1), font),
                           ("FONTSIZE", (0, 0), (-1, -1), 10.5),
                           ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e3f2fd")),
                           ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("LEFTPADDING", (0, 0), (-1, -1), 6),
                       ])))
    story.append(Spacer(1, 0.5 * cm))

    # 数据不足：只出质量说明，不输出技术结论。
    if run.score is None:
        story.append(Paragraph("⚠️ 数据质量说明", h2))
        story.append(Paragraph(run.summary or "有效帧占比过低，无法给出可靠的技术结论。", body))
        story.append(Spacer(1, 0.3 * cm))
        story.append(Paragraph(
            "重拍建议：正面或侧面全身入画、光线充足、避免水面反光遮挡、镜头保持水平，"
            "并确保视频包含完整的划水周期。", body))
        doc.build(story)
        return target

    # 雷达图
    story.append(Paragraph("📊 关键指标雷达图", h2))
    radar = _draw_radar(run.metrics_json, run.targets_json or {})
    bio = io.BytesIO()
    radar.save(bio, format="PNG")
    bio.seek(0)
    story.append(RLImage(bio, width=12 * cm, height=12 * cm))
    story.append(Spacer(1, 0.3 * cm))

    # 总评
    story.append(Paragraph("💬 教练总评", h2))
    story.append(Paragraph(run.summary or "（暂无）", body))
    story.append(Spacer(1, 0.3 * cm))

    # 核心指标表
    story.append(Paragraph("📐 核心指标明细", h2))
    rows = [["指标", "实测", "标准区间", "结论"]]
    from swimcoach.analysis.metrics import METRIC_META
    from swimcoach.analysis.standards import get_targets
    stroke_key = run.stroke.value.lower() if hasattr(run.stroke, "value") else run.stroke
    sex_key = run.sex
    tgts = run.targets_json or get_targets(stroke_key, sex_key)
    for key, label in METRIC_META.items():
        if key not in run.metrics_json or key not in tgts:
            continue
        lo, hi = tgts[key]
        val = run.metrics_json.get(key)
        if val is None:
            continue
        lo_s = "≥" + f"{lo:.1f}" if lo is not None else "—"
        hi_s = "≤" + f"{hi:.1f}" if hi is not None else "—"
        in_range = True
        if lo is not None and val < lo:
            in_range = False
        if hi is not None and val > hi:
            in_range = False
        verdict = "✅" if in_range else "⚠️"
        rows.append([label[0], f"{val:.2f}{label[1]}", f"{lo_s} / {hi_s}", verdict])
    tbl = Table(rows, colWidths=[4.5 * cm, 3 * cm, 4 * cm, 2 * cm])
    tbl.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), font),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1565c0")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
        ("ALIGN", (1, 1), (-2, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 0.3 * cm))

    # 对比图（如果有）
    if compare_frames:
        story.append(Paragraph("🎯 黄金对比（红=学员 / 绿=标准）", h2))
        row_imgs = []
        for i, img in enumerate(compare_frames[:6]):
            bio = io.BytesIO()
            img.save(bio, format="PNG")
            bio.seek(0)
            row_imgs.append(RLImage(bio, width=6 * cm, height=6 * cm))
        # 2 列排
        for i in range(0, len(row_imgs), 2):
            story.append(Table([row_imgs[i:i + 2]],
                              colWidths=[8 * cm, 8 * cm],
                              style=TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")])))
            story.append(Spacer(1, 0.1 * cm))
        story.append(Spacer(1, 0.3 * cm))

    # 诊断结论
    if run.findings_json:
        story.append(Paragraph("🔍 核心问题 & 处方", h2))
        for f in run.findings_json:
            sev = f.get("severity", "低")
            story.append(Paragraph(f"<b>{f.get('title', '')}</b>   "
                                   f"<font color='#{_SEVERITY_COLOR.get(sev, colors.grey).hexval()[2:]}'>"
                                   f"[{sev}]</font>", h3))
            story.append(Paragraph(f.get("evidence", ""), body))
            story.append(Paragraph(f"<b>为什么</b>：{f.get('why', '')}", body))
            story.append(Paragraph(f"<b>改法</b>：{f.get('fix', '')}", body))
            drills = f.get("drills", [])
            if drills:
                items = "".join(f"<li>{d}</li>" for d in drills)
                story.append(Paragraph(f"<b>针对性训练</b>：<ul>{items}</ul>", body))
            story.append(Spacer(1, 0.2 * cm))

    doc.build(story)
    return target
