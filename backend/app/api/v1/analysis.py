"""姿态分析 API：触发 / 查询 / 对比。"""

from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path
from typing import List, Optional

import numpy as np
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ...core.config import get_settings
from ...core.deps import get_current_user, scoped_coach_ids
from ...db.models import (
    AnalysisRun,
    AnalysisStatusEnum,
    RoleEnum,
    StrokeEnum,
    Template,
    TemplateKeyframe,
    TemplateVisibilityEnum,
    User,
    Video,
)
from ...db.session import get_db
from ...services.analyzer import run_analysis
from ...services.comparator import compare_sequences, compare_self
from ...services.keyframes import PHASE_TITLES, render_keyframes
from .schemas import AnalysisRunOut, AnalysisTrigger, CompareTrigger

router = APIRouter()


@router.post("/trigger", response_model=AnalysisRunOut)
async def trigger_analysis(
    inp: AnalysisTrigger,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> AnalysisRun:
    stmt = select(Video).options(selectinload(Video.student)).where(Video.id == inp.video_id)
    if scoped is not None:
        stmt = stmt.where(Video.coach_id.in_(scoped))
    video = (await db.execute(stmt)).scalar_one_or_none()
    if video is None:
        raise HTTPException(status_code=404, detail="视频不存在或无权访问")

    try:
        stroke = StrokeEnum(inp.stroke)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"无效泳姿 {inp.stroke}")

    run = AnalysisRun(
        coach_id=video.coach_id,
        video_id=video.id,
        student_id=video.student_id,
        stroke=stroke,
        sex=inp.sex,
        status=AnalysisStatusEnum.PENDING,
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)

    # 响应后执行；后台任务自行创建 DB session。
    background_tasks.add_task(run_analysis, run.id)
    return run


@router.get("/runs", response_model=List[AnalysisRunOut])
async def list_runs(
    student_id: Optional[str] = None,
    video_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> List[AnalysisRun]:
    stmt = select(AnalysisRun).order_by(AnalysisRun.created_at.desc())
    if scoped is not None:
        stmt = stmt.where(AnalysisRun.coach_id.in_(scoped))
    if student_id:
        stmt = stmt.where(AnalysisRun.student_id == student_id)
    if video_id:
        stmt = stmt.where(AnalysisRun.video_id == video_id)
    result = await db.execute(stmt)
    return result.scalars().all()


def _load_overlay(path: str, max_frames: int = 1800) -> dict:
    """读取 landmarks，输出前端画骨架所需的归一化坐标。"""
    data = np.load(path, allow_pickle=False)
    points = np.asarray(data["points"], dtype=np.float64)
    visibility = np.asarray(data["visibility"], dtype=np.float64)
    times = np.asarray(data["times"], dtype=np.float64)
    if len(times) > max_frames:
        keep = np.linspace(0, len(times) - 1, max_frames).round().astype(int)
        points, visibility, times = points[keep], visibility[keep], times[keep]
    points = np.nan_to_num(points, nan=0.0, posinf=0.0, neginf=0.0)
    return {
        "times": np.round(times, 3).tolist(),
        "points": np.round(points, 3).tolist(),
        "visibility": np.round(visibility, 2).tolist(),
    }


@router.get("/runs/{run_id}/overlay")
async def get_run_overlay(
    run_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> dict:
    stmt = (
        select(AnalysisRun)
        .options(selectinload(AnalysisRun.video))
        .where(AnalysisRun.id == run_id)
    )
    if scoped is not None:
        stmt = stmt.where(AnalysisRun.coach_id.in_(scoped))
    run = (await db.execute(stmt)).scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail="分析记录不存在")
    if not run.landmarks_path or not Path(run.landmarks_path).exists():
        raise HTTPException(status_code=400, detail="该分析记录暂无关键点数据")
    data = await asyncio.to_thread(_load_overlay, run.landmarks_path)
    return {
        "run_id": run.id,
        "video_url": run.video.url if run.video else None,
        "width": (run.video.width or 1280) if run.video else 1280,
        "height": (run.video.height or 720) if run.video else 720,
        **data,
    }


def _can_use_template(user: User, template: Template,
                      scoped: Optional[list[str]]) -> bool:
    if user.role == RoleEnum.SYSTEM_ADMIN:
        return True
    if template.visibility == TemplateVisibilityEnum.PUBLIC:
        return True
    if user.role == RoleEnum.HEAD_COACH:
        return scoped is None or template.author_id in scoped
    return template.author_id == user.id


async def _has_correct_keyframes(db: AsyncSession, template_id: str) -> bool:
    found = (await db.execute(
        select(TemplateKeyframe.id)
        .where(TemplateKeyframe.template_id == template_id,
               TemplateKeyframe.kind == "correct")
        .limit(1)
    )).scalar_one_or_none()
    return found is not None


async def _resolve_reference_template(db: AsyncSession, run: AnalysisRun, user: User,
                                      scoped: Optional[list[str]],
                                      template_id: Optional[str]) -> Optional[Template]:
    if template_id:
        template = await db.get(Template, template_id)
        if template is None:
            raise HTTPException(status_code=404, detail="标准模板不存在")
        if not _can_use_template(user, template, scoped):
            raise HTTPException(status_code=403, detail="无权使用该标准模板")
        return template

    if run.template_id:
        template = await db.get(Template, run.template_id)
        if (template is not None and _can_use_template(user, template, scoped)
                and await _has_correct_keyframes(db, template.id)):
            return template

    base = select(Template).where(
        Template.stroke == run.stroke,
        Template.video_path.is_not(None),
        Template.landmarks_path.is_not(None),
        exists().where(
            TemplateKeyframe.template_id == Template.id,
            TemplateKeyframe.kind == "correct",
        ),
    )
    own = base.where(Template.author_id == run.coach_id).order_by(Template.created_at.desc())
    template = (await db.execute(own)).scalars().first()
    if template is not None:
        return template
    public = base.where(
        Template.visibility == TemplateVisibilityEnum.PUBLIC,
    ).order_by(Template.created_at.desc())
    return (await db.execute(public)).scalars().first()


def _reference_signature(template: Template,
                         rows: list[TemplateKeyframe]) -> str:
    payload = {
        "template": template.id,
        "items": [
            {
                "id": row.id,
                "phase": row.phase,
                "kind": row.kind,
                "timestamp": row.timestamp_sec,
                "frame_index": row.frame_index,
                "notes": row.notes,
                "drills": row.drills_text,
                "targets": row.targets_json,
                "updated_at": row.updated_at.isoformat() if row.updated_at else None,
            }
            for row in rows
        ],
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


@router.get("/runs/{run_id}/keyframes")
async def get_run_keyframes(
    run_id: str,
    template_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> dict:
    stmt = (
        select(AnalysisRun)
        .options(selectinload(AnalysisRun.video))
        .where(AnalysisRun.id == run_id)
    )
    if scoped is not None:
        stmt = stmt.where(AnalysisRun.coach_id.in_(scoped))
    run = (await db.execute(stmt)).scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail="分析记录不存在")
    if not run.landmarks_path or not run.video:
        raise HTTPException(status_code=400, detail="该分析记录暂无关键点或视频数据")

    reference_template = await _resolve_reference_template(
        db, run, user, scoped, template_id,
    )
    references: dict[str, dict[str, dict]] = {}
    signature: Optional[str] = None
    if reference_template is not None:
        rows = (await db.execute(
            select(TemplateKeyframe)
            .where(TemplateKeyframe.template_id == reference_template.id)
            .order_by(TemplateKeyframe.created_at)
        )).scalars().all()
        for row in rows:
            entry = {
                "url": row.image_url,
                "title": f"{PHASE_TITLES.get(row.phase, row.phase)}"
                         f" · {'正确示范' if row.kind == 'correct' else '错误示范'}",
                "kind": row.kind,
                "timestamp": row.timestamp_sec,
                "notes": row.notes,
                "drills": row.drills_text,
                "targets": row.targets_json,
                "angles": row.angles_json,
                "feature": row.feature_json,
            }
            references.setdefault(row.phase, {})[row.kind] = entry
        signature = _reference_signature(reference_template, rows)

    out_dir = get_settings().upload_path / "keyframes" / run.id
    try:
        items = await asyncio.to_thread(
            render_keyframes, run.video.file_path, run.landmarks_path, run.id, out_dir,
            run.stroke.value if hasattr(run.stroke, "value") else str(run.stroke),
            references or None, signature,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "items": items,
        "reference_template": (
            {"id": reference_template.id, "name": reference_template.name}
            if reference_template is not None else None
        ),
    }


@router.get("/runs/{run_id}", response_model=AnalysisRunOut)
async def get_run(
    run_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> AnalysisRun:
    stmt = select(AnalysisRun).where(AnalysisRun.id == run_id)
    if scoped is not None:
        stmt = stmt.where(AnalysisRun.coach_id.in_(scoped))
    result = await db.execute(stmt)
    r = result.scalar_one_or_none()
    if r is None:
        raise HTTPException(status_code=404, detail="运行不存在")
    return r


@router.post("/compare")
async def compare(
    inp: CompareTrigger,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> dict:
    """返回对比帧 base64 PNG 列表，前端直接渲染。"""
    # 拿到主 run
    stmt = select(AnalysisRun).where(AnalysisRun.id == inp.run_id)
    if scoped is not None:
        stmt = stmt.where(AnalysisRun.coach_id.in_(scoped))
    main = (await db.execute(stmt)).scalar_one_or_none()
    if main is None:
        raise HTTPException(status_code=404, detail="学员分析记录不存在")
    if not main.landmarks_path:
        raise HTTPException(status_code=400, detail="该分析记录尚未完成姿态提取")

    import base64, io
    import numpy as np

    if inp.template_id:
        tpl = (await db.execute(select(Template).where(Template.id == inp.template_id))).scalar_one_or_none()
        if tpl is None or not tpl.landmarks_path:
            raise HTTPException(status_code=404, detail="模板不存在或无 landmarks")
        frames = compare_sequences(main.landmarks_path, tpl.landmarks_path)
        mode = "template"
    elif inp.baseline_run_id:
        stmt2 = select(AnalysisRun).where(AnalysisRun.id == inp.baseline_run_id)
        if scoped is not None:
            stmt2 = stmt2.where(AnalysisRun.coach_id.in_(scoped))
        base = (await db.execute(stmt2)).scalar_one_or_none()
        if base is None or not base.landmarks_path:
            raise HTTPException(status_code=404, detail="基线 run 不存在")
        frames = compare_self(base.landmarks_path, main.landmarks_path)
        mode = "self"
    else:
        raise HTTPException(status_code=400, detail="必须传 template_id 或 baseline_run_id")

    encoded = []
    for f in frames:
        bio = io.BytesIO()
        f.save(bio, format="PNG")
        encoded.append("data:image/png;base64," + base64.b64encode(bio.getvalue()).decode("ascii"))

    return {"mode": mode, "frames": encoded, "count": len(encoded)}
