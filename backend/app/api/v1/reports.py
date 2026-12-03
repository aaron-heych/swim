"""体检报告生成 + 下载。"""

from __future__ import annotations

import asyncio
import io
import uuid
from pathlib import Path

import base64
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ...core.config import get_settings
from ...core.deps import get_current_user, scoped_coach_ids
from ...db.models import AnalysisRun, RoleEnum, Student, User
from ...db.session import get_db
from ...services.comparator import compare_sequences
from ...services.report import build_report
from .schemas import ReportOut

router = APIRouter()


@router.post("/generate/{run_id}", response_model=ReportOut)
async def generate_report(
    run_id: str,
    template_id: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: list[str] | None = Depends(scoped_coach_ids),
) -> ReportOut:
    stmt = select(AnalysisRun).options(
        selectinload(AnalysisRun.video),
        selectinload(AnalysisRun.student),
    ).where(AnalysisRun.id == run_id)
    if scoped is not None:
        stmt = stmt.where(AnalysisRun.coach_id.in_(scoped))
    run = (await db.execute(stmt)).scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail="分析记录不存在")
    if run.status.value != "DONE":
        raise HTTPException(status_code=400, detail="分析未完成，无法生成报告")

    compare_frames = None
    if template_id and run.landmarks_path:
        from ...db.models import Template
        tpl = (await db.execute(select(Template).where(Template.id == template_id))).scalar_one_or_none()
        if tpl and tpl.landmarks_path:
            compare_frames = compare_sequences(run.landmarks_path, tpl.landmarks_path)

    pdf = await asyncio.to_thread(
        build_report, run, run.student, user.name, compare_frames
    )
    if pdf is None:
        raise HTTPException(status_code=400, detail="尚无指标数据")

    run.report_pdf_path = str(pdf)
    await db.flush()
    await db.refresh(run)

    s = get_settings()
    url = f"/files/reports/{pdf.name}"

    return ReportOut(
        run_id=run.id,
        pdf_url=url,
        summary=run.summary or "",
        findings=run.findings_json or [],
        score=run.score,
    )


@router.get("/download/{run_id}")
async def download_report(
    run_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: list[str] | None = Depends(scoped_coach_ids),
) -> FileResponse:
    stmt = select(AnalysisRun).where(AnalysisRun.id == run_id)
    if scoped is not None:
        stmt = stmt.where(AnalysisRun.coach_id.in_(scoped))
    run = (await db.execute(stmt)).scalar_one_or_none()
    if run is None or not run.report_pdf_path:
        raise HTTPException(status_code=404, detail="报告不存在")
    p = Path(run.report_pdf_path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="报告文件丢失")
    return FileResponse(p, media_type="application/pdf", filename=p.name)
