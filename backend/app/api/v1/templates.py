"""标准模板：教练可以上传示范视频 → 触发预分析 → 成为 PRIVATE 模板；
总教练可以发布为 PUBLIC 标准库让所有教练用。"""

from __future__ import annotations

import asyncio
import shutil
import uuid
from pathlib import Path
from typing import List, Optional
from urllib.parse import quote

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.config import get_settings
from ...core.deps import get_current_user, scoped_coach_ids
from ...db.models import (
    RoleEnum,
    StrokeEnum,
    Template,
    TemplateKeyframe,
    TemplateVisibilityEnum,
    User,
    Video,
)
from ...db.session import get_db
from ...services.keyframes import PHASE_TITLES, render_template_keyframe
from ...services.presets import ensure_user_presets
from ...services.template_pdf import build_template_pdf
from .schemas import (
    ReferenceOptionOut,
    TemplateIn,
    TemplateKeyframeIn,
    TemplateKeyframeOut,
    TemplateKeyframeUpdate,
    TemplateOut,
    TemplateUpdate,
)

router = APIRouter()


def _can_manage(user: User, template: Template) -> bool:
    return (
        user.role in (RoleEnum.SYSTEM_ADMIN, RoleEnum.HEAD_COACH)
        or template.author_id == user.id
    )


def _can_view(user: User, template: Template, scoped: Optional[list[str]]) -> bool:
    if user.role == RoleEnum.SYSTEM_ADMIN:
        return True
    if template.visibility == TemplateVisibilityEnum.PUBLIC:
        return True
    if user.role == RoleEnum.HEAD_COACH:
        return scoped is None or template.author_id in scoped
    return template.author_id == user.id


def _keyframe_dir(template_id: str) -> Path:
    return get_settings().upload_path / "template_keyframes" / template_id


async def _clear_template_keyframes(db: AsyncSession, template_id: str) -> None:
    rows = (await db.execute(
        select(TemplateKeyframe).where(TemplateKeyframe.template_id == template_id)
    )).scalars().all()
    for row in rows:
        Path(row.image_path).unlink(missing_ok=True)
        await db.delete(row)
    cache_dir = _keyframe_dir(template_id)
    if cache_dir.exists():
        shutil.rmtree(cache_dir, ignore_errors=True)


def _load_template_overlay(landmarks_path: str, video_path: str,
                           max_frames: int = 6000) -> dict:
    data = np.load(landmarks_path, allow_pickle=False)
    points = np.asarray(data["points"], dtype=np.float64)
    visibility = np.asarray(data["visibility"], dtype=np.float64)
    times = np.asarray(data["times"], dtype=np.float64)
    if len(times) > max_frames:
        keep = np.linspace(0, len(times) - 1, max_frames).round().astype(int)
        points, visibility, times = points[keep], visibility[keep], times[keep]
    points = np.nan_to_num(points, nan=0.0, posinf=0.0, neginf=0.0)

    cap = cv2.VideoCapture(video_path)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0) if cap.isOpened() else 0
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0) if cap.isOpened() else 0
    cap.release()
    return {
        "width": width or 1280,
        "height": height or 720,
        "times": np.round(times, 3).tolist(),
        "points": np.round(points, 3).tolist(),
        "visibility": np.round(visibility, 2).tolist(),
    }


@router.get("", response_model=List[TemplateOut])
async def list_templates(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> List[Template]:
    # 教练 / 负责人首次进入时生成四个泳姿的私有模板副本。
    if user.role in (RoleEnum.COACH, RoleEnum.HEAD_COACH):
        await ensure_user_presets(db, user)
    stmt = select(Template)
    if user.role == RoleEnum.SYSTEM_ADMIN:
        pass
    elif user.role == RoleEnum.HEAD_COACH:
        if scoped is not None:
            stmt = stmt.where(
                or_(
                    Template.visibility == TemplateVisibilityEnum.PUBLIC,
                    Template.author_id.in_(scoped),
                )
            )
    else:
        stmt = stmt.where(
            or_(
                Template.visibility == TemplateVisibilityEnum.PUBLIC,
                Template.author_id == user.id,
            )
        )
    stmt = stmt.order_by(Template.created_at.desc())
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/reference-options", response_model=List[ReferenceOptionOut])
async def list_reference_options(
    stroke: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> List[ReferenceOptionOut]:
    """可作为学员对比标准、且已完成关键动作标注的模板。"""
    try:
        stroke_enum = StrokeEnum(stroke)
    except ValueError:
        raise HTTPException(status_code=400, detail="无效泳姿")

    has_correct = exists().where(
        TemplateKeyframe.template_id == Template.id,
        TemplateKeyframe.kind == "correct",
    )
    stmt = select(Template).where(
        Template.stroke == stroke_enum,
        Template.video_path.is_not(None),
        Template.landmarks_path.is_not(None),
        has_correct,
    )
    if user.role == RoleEnum.COACH:
        stmt = stmt.where(or_(
            Template.visibility == TemplateVisibilityEnum.PUBLIC,
            Template.author_id == user.id,
        ))
    elif user.role == RoleEnum.HEAD_COACH and scoped is not None:
        stmt = stmt.where(or_(
            Template.visibility == TemplateVisibilityEnum.PUBLIC,
            Template.author_id.in_(scoped),
        ))
    stmt = stmt.order_by(Template.created_at.desc())
    templates = (await db.execute(stmt)).scalars().all()
    if not templates:
        return []

    counts = dict((await db.execute(
        select(TemplateKeyframe.template_id, func.count())
        .where(
            TemplateKeyframe.template_id.in_([item.id for item in templates]),
            TemplateKeyframe.kind == "correct",
        )
        .group_by(TemplateKeyframe.template_id)
    )).all())
    return [
        ReferenceOptionOut(
            id=item.id,
            name=item.name,
            stroke=item.stroke.value,
            sex=item.sex,
            visibility=item.visibility.value,
            keyframe_count=int(counts.get(item.id, 0)),
        )
        for item in templates
    ]


@router.post("", response_model=TemplateOut)
async def create_template(
    inp: TemplateIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Template:
    # PRIVATE 教练只能建自己的；PUBLIC 只有管理员/负责人能建
    vis = TemplateVisibilityEnum(inp.visibility)
    if vis == TemplateVisibilityEnum.PUBLIC and user.role not in (
        RoleEnum.SYSTEM_ADMIN,
        RoleEnum.HEAD_COACH,
    ):
        raise HTTPException(status_code=403, detail="仅管理员或教练负责人可发布 PUBLIC 模板")
    stroke = StrokeEnum(inp.stroke)
    course_json = None
    if inp.course_json:
        course_json = inp.course_json.model_dump()
        course_json["total_lessons"] = len(course_json["lessons"])
    t = Template(
        author_id=user.id, name=inp.name, stroke=stroke, sex=inp.sex,
        visibility=vis, description=inp.description, course_json=course_json,
    )
    db.add(t)
    await db.flush()
    await db.refresh(t)
    return t


@router.patch("/{template_id}", response_model=TemplateOut)
async def update_template(
    template_id: str,
    inp: TemplateUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Template:
    t = (await db.execute(select(Template).where(Template.id == template_id))).scalar_one_or_none()
    if t is None:
        raise HTTPException(status_code=404, detail="模板不存在")
    if not _can_manage(user, t):
        raise HTTPException(status_code=403, detail="不是模板作者")
    if inp.name is not None:
        name = inp.name.strip()
        if not name:
            raise HTTPException(status_code=422, detail="模板名称不能为空")
        t.name = name
    if "description" in inp.model_fields_set:
        t.description = inp.description
    if inp.course_json is not None:
        course_json = inp.course_json.model_dump()
        course_json["total_lessons"] = len(course_json["lessons"])
        t.course_json = course_json
    await db.flush()
    await db.refresh(t)
    return t


@router.get("/{template_id}/pdf")
async def download_template_pdf(
    template_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> Response:
    t = (await db.execute(select(Template).where(Template.id == template_id))).scalar_one_or_none()
    if t is None:
        raise HTTPException(status_code=404, detail="模板不存在")
    if not _can_view(user, t, scoped):
        raise HTTPException(status_code=403, detail="无权下载该模板")
    if not t.course_json or not t.course_json.get("lessons"):
        raise HTTPException(status_code=400, detail="该模板尚未编写课程计划，无法生成 PDF")

    author = await db.get(User, t.author_id)
    author_name = author.name if author else "教练"
    pdf_bytes = await asyncio.to_thread(build_template_pdf, t, author_name)
    filename = quote(f"{t.name}.pdf", safe="")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename*=utf-8''{filename}"},
    )


@router.post("/{template_id}/video", response_model=TemplateOut)
async def attach_template_video(
    template_id: str,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Template:
    t = (await db.execute(select(Template).where(Template.id == template_id))).scalar_one_or_none()
    if t is None:
        raise HTTPException(status_code=404, detail="模板不存在")
    if not _can_manage(user, t):
        raise HTTPException(status_code=403, detail="不是模板作者")

    ext = Path(file.filename or "").suffix.lower()
    if ext not in {".mp4", ".mov", ".avi", ".mkv", ".webm"}:
        raise HTTPException(status_code=400, detail="示范视频仅支持 mp4 / mov / avi / mkv / webm")

    s = get_settings()
    save_dir = s.upload_path / "templates"
    save_dir.mkdir(parents=True, exist_ok=True)
    fname = f"{uuid.uuid4().hex}{ext}"
    save_path = save_dir / fname
    with save_path.open("wb") as dst:
        shutil.copyfileobj(file.file, dst)

    old_video_path = t.video_path
    old_landmarks_path = t.landmarks_path

    # 预分析 landmarks
    try:
        from swimcoach.pose.extractor import PoseExtractor
        with PoseExtractor() as pe:
            seq = pe.extract(str(save_path), sample_fps=15.0)
        lm_dir = s.landmarks_path / "templates" / t.id
        lm_dir.mkdir(parents=True, exist_ok=True)
        lm_path = lm_dir / "landmarks.npz"
        seq.save(lm_path)
    except Exception as exc:
        save_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"模板姿态提取失败: {exc}")

    t.video_path = str(save_path)
    t.landmarks_path = str(lm_path)

    # 视频被替换后，旧时间戳全部失效，清理旧的标注与图片
    await _clear_template_keyframes(db, t.id)

    # 替换上传时清理旧文件，避免磁盘残留
    if old_video_path and old_video_path != str(save_path):
        Path(old_video_path).unlink(missing_ok=True)
    if old_landmarks_path and old_landmarks_path != str(lm_path):
        Path(old_landmarks_path).unlink(missing_ok=True)

    await db.flush()
    await db.refresh(t)
    return t


@router.get("/{template_id}/overlay")
async def template_overlay(
    template_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> dict:
    """标准视频的关键点序列，供前端播放时叠加骨架并截帧。"""
    t = (await db.execute(select(Template).where(Template.id == template_id))).scalar_one_or_none()
    if t is None:
        raise HTTPException(status_code=404, detail="模板不存在")
    if not _can_view(user, t, scoped):
        raise HTTPException(status_code=403, detail="无权查看该模板")
    if not t.video_path or not t.landmarks_path:
        raise HTTPException(status_code=400, detail="该模板尚未上传示范视频")
    if not Path(t.landmarks_path).exists():
        raise HTTPException(status_code=400, detail="模板关键点数据缺失，请重新上传视频")

    data = await asyncio.to_thread(_load_template_overlay, t.landmarks_path, t.video_path)
    return {
        "template_id": t.id,
        "name": t.name,
        "stroke": t.stroke.value,
        "video_url": t.video_url,
        **data,
    }


@router.get("/{template_id}/keyframes", response_model=List[TemplateKeyframeOut])
async def list_template_keyframes(
    template_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> List[TemplateKeyframe]:
    t = (await db.execute(select(Template).where(Template.id == template_id))).scalar_one_or_none()
    if t is None:
        raise HTTPException(status_code=404, detail="模板不存在")
    if not _can_view(user, t, scoped):
        raise HTTPException(status_code=403, detail="无权查看该模板")
    rows = (await db.execute(
        select(TemplateKeyframe)
        .where(TemplateKeyframe.template_id == template_id)
        .order_by(TemplateKeyframe.created_at)
    )).scalars().all()
    return rows


@router.post("/{template_id}/keyframes", response_model=TemplateKeyframeOut)
async def save_template_keyframe(
    template_id: str,
    inp: TemplateKeyframeIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TemplateKeyframe:
    t = (await db.execute(select(Template).where(Template.id == template_id))).scalar_one_or_none()
    if t is None:
        raise HTTPException(status_code=404, detail="模板不存在")
    if not _can_manage(user, t):
        raise HTTPException(status_code=403, detail="不是模板作者")
    if not t.video_path or not t.landmarks_path:
        raise HTTPException(status_code=400, detail="请先上传示范视频")
    if not Path(t.video_path).exists() or not Path(t.landmarks_path).exists():
        raise HTTPException(status_code=400, detail="示范视频或关键点数据缺失")

    title = f"{PHASE_TITLES[inp.phase]} · {'正确示范' if inp.kind == 'correct' else '错误示范'}"
    out_dir = _keyframe_dir(t.id)
    out_path = out_dir / f"{inp.phase.lower()}_{inp.kind}.jpg"
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        result = await asyncio.to_thread(
            render_template_keyframe, t.video_path, t.landmarks_path,
            inp.timestamp_sec, title, out_path, inp.phase,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    row = (await db.execute(
        select(TemplateKeyframe).where(
            TemplateKeyframe.template_id == t.id,
            TemplateKeyframe.phase == inp.phase,
            TemplateKeyframe.kind == inp.kind,
        )
    )).scalar_one_or_none()
    if row is None:
        row = TemplateKeyframe(
            template_id=t.id, phase=inp.phase, kind=inp.kind, image_path=str(out_path),
        )
        db.add(row)

    row.timestamp_sec = result["timestamp_sec"]
    row.frame_index = result["frame_index"]
    row.image_path = str(out_path)
    row.notes = (inp.notes or "").strip() or None
    row.drills_text = (inp.drills_text or "").strip() or None
    row.targets_json = inp.targets or None
    row.angles_json = result["angles"]
    row.feature_json = result["feature"]
    await db.flush()
    await db.refresh(row)
    return row


@router.patch("/{template_id}/keyframes/{keyframe_id}", response_model=TemplateKeyframeOut)
async def update_template_keyframe(
    template_id: str,
    keyframe_id: str,
    inp: TemplateKeyframeUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TemplateKeyframe:
    t = (await db.execute(select(Template).where(Template.id == template_id))).scalar_one_or_none()
    if t is None:
        raise HTTPException(status_code=404, detail="模板不存在")
    if not _can_manage(user, t):
        raise HTTPException(status_code=403, detail="不是模板作者")
    row = (await db.execute(
        select(TemplateKeyframe).where(
            TemplateKeyframe.id == keyframe_id,
            TemplateKeyframe.template_id == template_id,
        )
    )).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="标注不存在")

    data = inp.model_dump(exclude_unset=True)
    if "notes" in data:
        row.notes = (data["notes"] or "").strip() or None
    if "drills_text" in data:
        row.drills_text = (data["drills_text"] or "").strip() or None
    if "targets" in data:
        row.targets_json = data["targets"] or None
    await db.flush()
    await db.refresh(row)
    return row


@router.delete("/{template_id}/keyframes/{keyframe_id}", status_code=204)
async def delete_template_keyframe(
    template_id: str,
    keyframe_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    t = (await db.execute(select(Template).where(Template.id == template_id))).scalar_one_or_none()
    if t is None:
        raise HTTPException(status_code=404, detail="模板不存在")
    if not _can_manage(user, t):
        raise HTTPException(status_code=403, detail="不是模板作者")
    row = (await db.execute(
        select(TemplateKeyframe).where(
            TemplateKeyframe.id == keyframe_id,
            TemplateKeyframe.template_id == template_id,
        )
    )).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="标注不存在")
    Path(row.image_path).unlink(missing_ok=True)
    await db.delete(row)
    return Response(status_code=204)


@router.patch("/{template_id}/visibility", response_model=TemplateOut)
async def set_visibility(
    template_id: str,
    visibility: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Template:
    t = (await db.execute(select(Template).where(Template.id == template_id))).scalar_one_or_none()
    if t is None:
        raise HTTPException(status_code=404, detail="模板不存在")
    if not _can_manage(user, t):
        raise HTTPException(status_code=403, detail="不是模板作者")
    if visibility == "PUBLIC" and user.role not in (
        RoleEnum.SYSTEM_ADMIN,
        RoleEnum.HEAD_COACH,
    ):
        raise HTTPException(status_code=403, detail="仅管理员或教练负责人可发布 PUBLIC")
    t.visibility = TemplateVisibilityEnum(visibility)
    await db.flush()
    await db.refresh(t)
    return t


@router.delete("/{template_id}", status_code=204)
async def delete_template(
    template_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    t = (await db.execute(select(Template).where(Template.id == template_id))).scalar_one_or_none()
    if t is None:
        raise HTTPException(status_code=404, detail="模板不存在")
    if not _can_manage(user, t):
        raise HTTPException(status_code=403, detail="不是模板作者")
    await _clear_template_keyframes(db, t.id)
    await db.delete(t)
    return Response(status_code=204)
