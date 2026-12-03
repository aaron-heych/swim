"""视频上传 + 列出 + 元信息更新。"""

from __future__ import annotations

import shutil
import time
import uuid
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ...core.config import get_settings
from ...core.deps import get_current_user, scoped_coach_ids
from ...db.models import AnalysisRun, RoleEnum, Student, Template, User, Video
from ...db.session import get_db
from .schemas import VideoOut, VideoUpdate

router = APIRouter()

ALLOWED_EXT = {".mp4", ".mov", ".avi", ".mkv", ".webm"}


@router.get("", response_model=List[VideoOut])
async def list_videos(
    student_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> List[Video]:
    stmt = select(Video).options(
        selectinload(Video.student), selectinload(Video.coach)
    ).order_by(Video.created_at.desc())
    if scoped is not None:
        stmt = stmt.where(Video.coach_id.in_(scoped))
    if student_id:
        stmt = stmt.where(Video.student_id == student_id)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("", response_model=VideoOut)
async def upload_video(
    file: UploadFile = File(...),
    student_id: str = Form(...),
    title: str = Form(...),
    stroke: Optional[str] = Form(None),
    sex: Optional[str] = Form(None),
    note: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> Video:
    # 教练隔离：确保 student 归当前教练 / 团队
    student_stmt = select(Student).where(Student.id == student_id)
    if scoped is not None:
        student_stmt = student_stmt.where(Student.coach_id.in_(scoped))
    student = (await db.execute(student_stmt)).scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=404, detail="学员不存在")

    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(status_code=400, detail=f"不支持的格式: {ext}")

    s = get_settings()
    save_dir = s.upload_path / time.strftime("%Y%m")
    save_dir.mkdir(parents=True, exist_ok=True)
    fname = f"{uuid.uuid4().hex}{ext}"
    save_path = save_dir / fname

    with save_path.open("wb") as dst:
        shutil.copyfileobj(file.file, dst)

    import cv2
    cap = cv2.VideoCapture(str(save_path))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    cap.release()
    duration = int(total / fps) if fps and total else None

    url = f"/files/uploads/{save_path.relative_to(s.upload_path).as_posix()}"

    video = Video(
        coach_id=student.coach_id,
        student_id=student.id,
        title=title,
        file_path=str(save_path),
        url=url,
        duration_sec=duration,
        width=width, height=height,
        stroke=stroke, sex=sex, note=note,
    )
    db.add(video)
    await db.flush()
    await db.refresh(video)
    return video


@router.patch("/{video_id}", response_model=VideoOut)
async def update_video(video_id: str, inp: VideoUpdate,
                       db: AsyncSession = Depends(get_db),
                       user: User = Depends(get_current_user),
                       scoped: Optional[list[str]] = Depends(scoped_coach_ids)) -> Video:
    stmt = select(Video).where(Video.id == video_id)
    if scoped is not None:
        stmt = stmt.where(Video.coach_id.in_(scoped))
    result = await db.execute(stmt)
    v = result.scalar_one_or_none()
    if v is None:
        raise HTTPException(status_code=404, detail="视频不存在")
    for k, val in inp.model_dump(exclude_unset=True).items():
        setattr(v, k, val)
    await db.flush()
    await db.refresh(v)
    return v


@router.delete("/{video_id}", status_code=204)
async def delete_video(video_id: str,
                       db: AsyncSession = Depends(get_db),
                       user: User = Depends(get_current_user),
                       scoped: Optional[list[str]] = Depends(scoped_coach_ids)) -> Response:
    stmt = select(Video).where(Video.id == video_id)
    if scoped is not None:
        stmt = stmt.where(Video.coach_id.in_(scoped))
    result = await db.execute(stmt)
    v = result.scalar_one_or_none()
    if v is None:
        raise HTTPException(status_code=404, detail="视频不存在")

    file_path = Path(v.file_path)
    upload_root = get_settings().upload_path

    # 先删关联分析记录（landmarks / 报告 / 关键帧缓存），避免外键约束报 500
    runs = (
        await db.execute(select(AnalysisRun).where(AnalysisRun.video_id == video_id))
    ).scalars().all()
    for run in runs:
        for path_str in (run.landmarks_path, run.report_pdf_path):
            if path_str:
                Path(path_str).unlink(missing_ok=True)
        shutil.rmtree(upload_root / "keyframes" / run.id, ignore_errors=True)
        await db.delete(run)
    if runs:
        await db.flush()

    # 模板若引用该视频，解除引用（模板内容本身保留）
    await db.execute(
        update(Template).where(Template.video_id == video_id).values(video_id=None)
    )
    await db.delete(v)
    await db.flush()

    try:
        file_path.unlink(missing_ok=True)
    except OSError:
        pass
    return Response(status_code=204)
