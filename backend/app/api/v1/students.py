"""学员档案：教练只能看自己的学员；总教练看全部。"""

from __future__ import annotations

import asyncio
from datetime import date, datetime, time
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ...core.config import get_settings
from ...core.deps import get_current_user, scoped_coach_ids
from ...db.models import (
    AppSetting,
    GenderEnum,
    RoleEnum,
    Student,
    StudentStatusEnum,
    User,
    Venue,
)
from ...db.session import get_db
from ...services.certificate import build_certificate_pdf
from .schemas import GraduateIn, StudentIn, StudentOut, StudentUpdate

router = APIRouter()


def _student_out(s: Student, coach_name: Optional[str] = None) -> StudentOut:
    coach = s.__dict__.get("coach")
    venue = s.__dict__.get("venue")
    return StudentOut(
        id=s.id,
        coach_id=s.coach_id,
        coach_name=coach_name or (coach.name if coach else None),
        name=s.name,
        gender=s.gender.value if s.gender else None,
        birth_date=s.birth_date,
        phone=s.phone,
        guardian_name=s.guardian_name,
        guardian_relation=s.guardian_relation,
        guardian_phone=s.guardian_phone,
        height=s.height,
        weight=s.weight,
        venue_id=s.venue_id,
        venue_name=venue.name if venue else None,
        status=s.status.value if s.status else StudentStatusEnum.LEARNING.value,
        note=s.note,
        graduated_at=s.graduated_at,
        graduation_comment=s.graduation_comment,
        graduation_course=s.graduation_course,
        certificate_url=(
            f"/files/reports/{Path(s.certificate_pdf_path).name}"
            if s.certificate_pdf_path else None
        ),
        created_at=s.created_at,
    )


async def _ensure_venue(db: AsyncSession, venue_id: Optional[str]) -> None:
    if not venue_id:
        return
    venue = await db.get(Venue, venue_id)
    if venue is None:
        raise HTTPException(status_code=404, detail="场馆不存在")
    if not venue.is_active:
        raise HTTPException(status_code=400, detail="该场馆已停用，请选择其他场馆")


def _scoped_student(student_id: str, scoped: Optional[list[str]]):
    stmt = (
        select(Student)
        .options(selectinload(Student.coach), selectinload(Student.venue))
        .where(Student.id == student_id)
    )
    if scoped is not None:
        stmt = stmt.where(Student.coach_id.in_(scoped))
    return stmt


@router.get("", response_model=List[StudentOut])
async def list_students(
    keyword: Optional[str] = None,
    coach_id: Optional[str] = None,
    status: Optional[str] = None,
    venue_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> List[StudentOut]:
    # 教练忽略 coach_id 参数，只能查询自己的学员；负责人只看团队。
    stmt = select(Student).options(selectinload(Student.coach), selectinload(Student.venue))
    if scoped is not None:
        stmt = stmt.where(Student.coach_id.in_(scoped))
        if coach_id and coach_id in scoped:
            stmt = stmt.where(Student.coach_id == coach_id)
    elif coach_id:
        stmt = stmt.where(Student.coach_id == coach_id)
    if status in ("LEARNING", "GRADUATED"):
        stmt = stmt.where(Student.status == StudentStatusEnum(status))
    if venue_id:
        stmt = stmt.where(Student.venue_id == venue_id)
    if keyword and keyword.strip():
        pattern = f"%{keyword.strip()}%"
        stmt = stmt.where(
            or_(
                Student.name.ilike(pattern),
                Student.phone.ilike(pattern),
                Student.guardian_phone.ilike(pattern),
            )
        )
    stmt = stmt.order_by(Student.created_at.desc(), Student.id.desc())
    result = await db.execute(stmt)
    return [_student_out(s) for s in result.scalars().all()]


@router.get("/{student_id}", response_model=StudentOut)
async def get_student(
    student_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> StudentOut:
    result = await db.execute(_scoped_student(student_id, scoped))
    student = result.scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=404, detail="学员不存在")
    return _student_out(student)


@router.post("", response_model=StudentOut)
async def create_student(
    inp: StudentIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    coach_id: Optional[str] = None,
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> StudentOut:
    if user.role == RoleEnum.COACH:
        coach_id = user.id
    else:
        coach_id = coach_id or user.id
        if scoped is not None and coach_id not in scoped:
            raise HTTPException(status_code=403, detail="不能为该教练建档")
    coach = await db.get(User, coach_id)
    if coach is None:
        raise HTTPException(status_code=404, detail="归属教练不存在")

    venue_id = inp.venue_id or coach.default_venue_id
    await _ensure_venue(db, venue_id)

    student = Student(
        coach_id=coach_id,
        name=inp.name,
        gender=GenderEnum(inp.gender) if inp.gender else None,
        birth_date=inp.birth_date,
        phone=inp.phone,
        guardian_name=inp.guardian_name,
        guardian_relation=inp.guardian_relation,
        guardian_phone=inp.guardian_phone,
        height=inp.height,
        weight=inp.weight,
        venue_id=venue_id,
        status=StudentStatusEnum(inp.status),
        note=inp.note,
    )
    db.add(student)
    await db.flush()
    loaded = (
        await db.execute(_scoped_student(student.id, scoped))
    ).scalar_one()
    return _student_out(loaded)


@router.patch("/{student_id}", response_model=StudentOut)
async def update_student(
    student_id: str,
    inp: StudentUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> StudentOut:
    result = await db.execute(_scoped_student(student_id, scoped))
    student = result.scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=404, detail="学员不存在")

    merged = {
        "name": student.name,
        "gender": student.gender.value if student.gender else None,
        "birth_date": student.birth_date,
        "phone": student.phone,
        "guardian_name": student.guardian_name,
        "guardian_relation": student.guardian_relation,
        "guardian_phone": student.guardian_phone,
        "height": student.height,
        "weight": student.weight,
        "venue_id": student.venue_id,
        "status": student.status.value if student.status else "LEARNING",
        "note": student.note,
    }
    merged.update(inp.model_dump(exclude_unset=True))
    try:
        validated = StudentIn(**merged)
    except ValidationError as exc:
        detail = "；".join(str(item["msg"]) for item in exc.errors())
        raise HTTPException(status_code=422, detail=detail)

    await _ensure_venue(db, validated.venue_id)
    for key, value in validated.model_dump().items():
        if key == "gender":
            value = GenderEnum(value) if value else None
        elif key == "status":
            value = StudentStatusEnum(value)
        setattr(student, key, value)
    await db.flush()
    loaded = (
        await db.execute(_scoped_student(student.id, scoped))
    ).scalar_one()
    return _student_out(loaded)


@router.post("/{student_id}/graduate", response_model=StudentOut)
async def graduate_student(
    student_id: str,
    inp: GraduateIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> StudentOut:
    result = await db.execute(_scoped_student(student_id, scoped))
    student = result.scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=404, detail="学员不存在")

    completed_on = inp.graduated_at or date.today()
    course = inp.course or "游泳课程"
    coach_name = student.coach.name if student.coach else user.name
    venue_name = student.venue.name if student.venue else None
    site_row = await db.get(AppSetting, "site_name")
    site_name = site_row.value if site_row and site_row.value else "游泳教学"

    pdf_bytes = await asyncio.to_thread(
        build_certificate_pdf,
        student_name=student.name,
        coach_name=coach_name,
        course_name=course,
        comment=inp.comment,
        venue_name=venue_name,
        completed_on=completed_on,
        site_name=site_name,
    )
    cert_path = get_settings().reports_path / f"cert_{student.id}.pdf"
    cert_path.write_bytes(pdf_bytes)

    student.status = StudentStatusEnum.GRADUATED
    student.graduated_at = datetime.combine(completed_on, time.min)
    student.graduation_comment = inp.comment
    student.graduation_course = course
    student.certificate_pdf_path = str(cert_path)
    await db.flush()

    loaded = (await db.execute(_scoped_student(student.id, scoped))).scalar_one()
    return _student_out(loaded)


@router.get("/{student_id}/certificate")
async def download_certificate(
    student_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> FileResponse:
    result = await db.execute(_scoped_student(student_id, scoped))
    student = result.scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=404, detail="学员不存在")
    if not student.certificate_pdf_path:
        raise HTTPException(status_code=404, detail="该学员尚未结课，暂无奖状")
    path = Path(student.certificate_pdf_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="奖状文件丢失，请重新结课生成")
    return FileResponse(
        path, media_type="application/pdf", filename=f"{student.name}-结课证书.pdf"
    )


@router.delete("/{student_id}", status_code=204)
async def delete_student(
    student_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> Response:
    result = await db.execute(_scoped_student(student_id, scoped))
    student = result.scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=404, detail="学员不存在")
    await db.delete(student)
    return Response(status_code=204)
