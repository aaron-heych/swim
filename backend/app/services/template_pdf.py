"""课程模板 PDF：生成可直接打印给学员的课程计划（ReportLab）。"""

from __future__ import annotations

import io
from datetime import datetime
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from xml.sax.saxutils import escape

from .report import _register_font

STROKE_LABELS = {
    "FREESTYLE": "自由泳",
    "BREASTSTROKE": "蛙泳",
    "BACKSTROKE": "仰泳",
    "BUTTERFLY": "蝶泳",
    "MIXED": "混合",
}
SEX_LABELS = {"male": "男", "female": "女"}


def _text(value: Any, default: str = "—") -> str:
    if value is None:
        return default
    text = str(value).strip()
    return escape(text) if text else default


def _multiline(value: Any) -> str:
    return _text(value).replace("\n", "<br/>")


def build_template_pdf(template, author_name: str) -> bytes:
    course = template.course_json or {}
    lessons = course.get("lessons") or []
    total_lessons = course.get("total_lessons") or len(lessons)
    stroke = template.stroke.value if hasattr(template.stroke, "value") else template.stroke
    font = _register_font()

    styles = getSampleStyleSheet()
    h1 = ParagraphStyle(
        "tpl_h1", parent=styles["Title"], fontName=font, fontSize=20, leading=26,
        textColor=colors.HexColor("#0d47a1"), spaceAfter=4,
    )
    subtitle = ParagraphStyle(
        "tpl_subtitle", parent=styles["Normal"], fontName=font, fontSize=9.5,
        textColor=colors.HexColor("#78909c"), spaceAfter=14,
    )
    h2 = ParagraphStyle(
        "tpl_h2", parent=styles["Heading2"], fontName=font, fontSize=13, leading=18,
        textColor=colors.HexColor("#1565c0"), spaceBefore=6, spaceAfter=6,
    )
    body = ParagraphStyle(
        "tpl_body", parent=styles["Normal"], fontName=font, fontSize=10.5, leading=16,
    )
    label = ParagraphStyle(
        "tpl_label", parent=body, textColor=colors.HexColor("#607d8b"), fontSize=9.5,
    )
    note = ParagraphStyle(
        "tpl_note", parent=styles["Normal"], fontName=font, fontSize=9, leading=14,
        textColor=colors.HexColor("#78909c"),
    )

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=1.8 * cm, bottomMargin=1.8 * cm,
        title=template.name, author=author_name,
    )
    story = []

    story.append(Paragraph("游泳课程教学模板", h1))
    story.append(Paragraph(
        f"主编教练：{_text(author_name)}　·　生成日期：{datetime.now():%Y-%m-%d}",
        subtitle,
    ))

    meta = [
        ["模板名称", _text(template.name)],
        ["泳姿", STROKE_LABELS.get(stroke, "—")],
        ["示范性别", SEX_LABELS.get(template.sex, _text(template.sex))],
        ["总课时", f"{total_lessons} 课" if total_lessons else "—"],
        ["适用对象", _multiline(course.get("audience"))],
        ["结课目标", _multiline(course.get("final_goal"))],
        ["模板说明", _multiline(template.description)],
    ]
    meta_rows = [
        [Paragraph(key, label), Paragraph(value, body)] for key, value in meta
    ]
    meta_table = Table(meta_rows, colWidths=[3 * cm, 14 * cm])
    meta_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e3f2fd")),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#b0bec5")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 0.5 * cm))

    if not lessons:
        story.append(Paragraph("该模板尚未编写逐课内容。", body))
    else:
        story.append(Paragraph("逐课教学计划", h2))
        for index, lesson in enumerate(lessons, start=1):
            order = lesson.get("order") or index
            block = [
                Paragraph(f"第 {order} 课 · {_text(lesson.get('title'))}", h2),
                Paragraph(f"<b>本课目标：</b>{_multiline(lesson.get('objective'))}", body),
                Paragraph(f"<b>教学内容：</b>{_multiline(lesson.get('content'))}", body),
            ]
            drills = lesson.get("drills") or []
            if drills:
                drill_html = "<br/>".join(f"· {_text(item)}" for item in drills)
                block.append(Paragraph(f"<b>练习安排：</b><br/>{drill_html}", body))
            pass_table = Table(
                [[Paragraph(
                    f"<b>达标标准：</b>{_multiline(lesson.get('pass_standard'))}", body
                )]],
                colWidths=[17 * cm],
            )
            pass_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f0f9eb")),
                ("BOX", (0, 0), (-1, -1), 0.3, colors.HexColor("#c5e1a5")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]))
            block.append(pass_table)
            story.append(KeepTogether(block))
            story.append(Spacer(1, 0.45 * cm))

    story.append(Spacer(1, 0.4 * cm))
    story.append(Paragraph(
        "说明：课程进度应根据学员水性、安全情况和实际达标情况调整，"
        "不承诺固定天数内必然达标；未达标时请安排针对性复习。",
        note,
    ))

    def _page_footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont(font, 8)
        canvas.setFillColor(colors.HexColor("#90a4ae"))
        page_label = f"第 {doc_obj.page} 页" if font != "Helvetica" else f"Page {doc_obj.page}"
        canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm, page_label)
        canvas.restoreState()

    doc.build(story, onFirstPage=_page_footer, onLaterPages=_page_footer)
    return buf.getvalue()
