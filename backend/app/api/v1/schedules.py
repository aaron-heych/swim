"""课表：按小时一节；教练隔离，总教练可查看全部。"""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ...core.deps import get_current_user, scope_allows, scoped_coach_ids
from ...db.models import (
    RoleEnum,
    Schedule,
    ScheduleShare,
    ScheduleStatusEnum,
    StrokeEnum,
    Student,
    User,
    Venue,
)
from ...db.session import get_db
from .schemas import (
    PublicScheduleLesson,
    PublicScheduleOut,
    ScheduleIn,
    ScheduleOut,
    ScheduleShareIn,
    ScheduleShareOut,
    ScheduleUpdate,
)

router = APIRouter()
share_router = APIRouter()
public_router = APIRouter()

MAX_RANGE_DAYS = 90


def _schedule_out(s: Schedule) -> ScheduleOut:
    coach = s.__dict__.get("coach")
    venue = s.__dict__.get("venue")
    student = s.__dict__.get("student")
    return ScheduleOut(
        id=s.id,
        coach_id=s.coach_id,
        coach_name=coach.name if coach else None,
        venue_id=s.venue_id,
        venue_name=venue.name if venue else None,
        student_id=s.student_id,
        student_name=student.name if student else None,
        title=s.title,
        stroke=s.stroke.value if s.stroke else None,
        start_at=s.start_at,
        duration_minutes=s.duration_minutes,
        status=s.status.value if s.status else ScheduleStatusEnum.SCHEDULED.value,
        note=s.note,
        created_at=s.created_at,
    )


def _share_out(item: ScheduleShare) -> ScheduleShareOut:
    coach = item.__dict__.get("coach")
    venue = item.__dict__.get("venue")
    return ScheduleShareOut(
        id=item.id,
        token=item.token,
        coach_id=item.coach_id,
        coach_name=coach.name if coach else None,
        venue_id=item.venue_id,
        venue_name=venue.name if venue else None,
        created_at=item.created_at,
        revoked_at=item.revoked_at,
    )


def _parse_range(from_at: Optional[str], to_at: Optional[str]):
    now = datetime.now()
    try:
        start = datetime.fromisoformat(from_at) if from_at else now.replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        end = datetime.fromisoformat(to_at) if to_at else start + timedelta(days=7)
    except ValueError:
        raise HTTPException(status_code=400, detail="时间格式应为 ISO 8601")
    if end <= start:
        raise HTTPException(status_code=400, detail="结束时间必须晚于开始时间")
    if end - start > timedelta(days=MAX_RANGE_DAYS):
        raise HTTPException(status_code=400, detail=f"单次查询不能超过 {MAX_RANGE_DAYS} 天")
    return start, end


async def _get_venue(db: AsyncSession, venue_id: str) -> Venue:
    venue = await db.get(Venue, venue_id)
    if venue is None:
        raise HTTPException(status_code=404, detail="场馆不存在")
    if not venue.is_active:
        raise HTTPException(status_code=400, detail="该场馆已停用，不能排课")
    return venue


async def _check_student(db: AsyncSession, student_id: Optional[str], coach_id: str) -> None:
    if not student_id:
        return
    student = await db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="学员不存在")
    if student.coach_id != coach_id:
        raise HTTPException(status_code=400, detail="该学员不属于所选教练")


async def _check_conflict(
    db: AsyncSession,
    coach_id: str,
    start_at: datetime,
    exclude_id: Optional[str] = None,
) -> None:
    stmt = select(Schedule.id).where(
        Schedule.coach_id == coach_id,
        Schedule.start_at == start_at,
        Schedule.status != ScheduleStatusEnum.CANCELLED,
    )
    if exclude_id:
        stmt = stmt.where(Schedule.id != exclude_id)
    if (await db.execute(stmt)).scalar_one_or_none():
        raise HTTPException(status_code=409, detail="该教练在此时间已有课程")


def _load_stmt(schedule_id: str):
    return (
        select(Schedule)
        .options(
            selectinload(Schedule.coach),
            selectinload(Schedule.venue),
            selectinload(Schedule.student),
        )
        .where(Schedule.id == schedule_id)
    )


@router.get("", response_model=List[ScheduleOut])
async def list_schedules(
    from_at: Optional[str] = Query(None, alias="from"),
    to_at: Optional[str] = Query(None, alias="to"),
    venue_id: Optional[str] = None,
    coach_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> List[ScheduleOut]:
    start, end = _parse_range(from_at, to_at)
    stmt = (
        select(Schedule)
        .options(
            selectinload(Schedule.coach),
            selectinload(Schedule.venue),
            selectinload(Schedule.student),
        )
        .where(Schedule.start_at >= start, Schedule.start_at < end)
    )
    if scoped is not None:
        stmt = stmt.where(Schedule.coach_id.in_(scoped))
        if coach_id and coach_id in scoped:
            stmt = stmt.where(Schedule.coach_id == coach_id)
    elif coach_id:
        stmt = stmt.where(Schedule.coach_id == coach_id)
    if venue_id:
        stmt = stmt.where(Schedule.venue_id == venue_id)
    stmt = stmt.order_by(Schedule.start_at.asc())
    rows = (await db.execute(stmt)).scalars().all()
    return [_schedule_out(item) for item in rows]


@router.post("", response_model=ScheduleOut)
async def create_schedule(
    inp: ScheduleIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> ScheduleOut:
    if user.role == RoleEnum.COACH:
        target_coach = user.id
    else:
        target_coach = inp.coach_id or user.id
        if not scope_allows(scoped, target_coach):
            raise HTTPException(status_code=403, detail="不能为该教练排课")
    coach = await db.get(User, target_coach)
    if coach is None:
        raise HTTPException(status_code=404, detail="教练不存在")
    await _get_venue(db, inp.venue_id)
    await _check_student(db, inp.student_id, target_coach)
    await _check_conflict(db, target_coach, inp.start_at)

    item = Schedule(
        coach_id=target_coach,
        venue_id=inp.venue_id,
        student_id=inp.student_id,
        title=inp.title,
        stroke=StrokeEnum(inp.stroke) if inp.stroke else None,
        start_at=inp.start_at,
        status=ScheduleStatusEnum(inp.status),
        note=inp.note,
    )
    db.add(item)
    await db.flush()
    loaded = (await db.execute(_load_stmt(item.id))).scalar_one()
    return _schedule_out(loaded)


@router.patch("/{schedule_id}", response_model=ScheduleOut)
async def update_schedule(
    schedule_id: str,
    inp: ScheduleUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> ScheduleOut:
    item = (await db.execute(_load_stmt(schedule_id))).scalar_one_or_none()
    if item is None or not scope_allows(scoped, item.coach_id):
        raise HTTPException(status_code=404, detail="课程不存在")

    target_coach = item.coach_id
    if inp.coach_id and inp.coach_id != item.coach_id:
        if user.role == RoleEnum.COACH or not scope_allows(scoped, inp.coach_id):
            raise HTTPException(status_code=403, detail="不能修改为该教练的课程")
        if await db.get(User, inp.coach_id) is None:
            raise HTTPException(status_code=404, detail="教练不存在")
        target_coach = inp.coach_id

    venue_id = inp.venue_id if inp.venue_id is not None else item.venue_id
    student_id = inp.student_id if "student_id" in inp.model_fields_set else item.student_id
    start_at = inp.start_at or item.start_at
    await _get_venue(db, venue_id)
    await _check_student(db, student_id, target_coach)
    await _check_conflict(db, target_coach, start_at, exclude_id=schedule_id)

    item.coach_id = target_coach
    item.venue_id = venue_id
    item.student_id = student_id
    item.start_at = start_at
    if inp.title is not None:
        item.title = inp.title
    if "stroke" in inp.model_fields_set:
        item.stroke = StrokeEnum(inp.stroke) if inp.stroke else None
    if inp.status is not None:
        item.status = ScheduleStatusEnum(inp.status)
    if "note" in inp.model_fields_set:
        item.note = inp.note
    await db.flush()
    loaded = (await db.execute(_load_stmt(schedule_id))).scalar_one()
    return _schedule_out(loaded)


@router.delete("/{schedule_id}", status_code=204)
async def delete_schedule(
    schedule_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> Response:
    item = await db.get(Schedule, schedule_id)
    if item is None or not scope_allows(scoped, item.coach_id):
        raise HTTPException(status_code=404, detail="课程不存在")
    await db.delete(item)
    return Response(status_code=204)


# ======= 课表分享 =======
@share_router.get("", response_model=List[ScheduleShareOut])
async def list_shares(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> List[ScheduleShareOut]:
    stmt = (
        select(ScheduleShare)
        .options(selectinload(ScheduleShare.coach), selectinload(ScheduleShare.venue))
        .order_by(ScheduleShare.created_at.desc())
    )
    if scoped is not None:
        stmt = stmt.where(ScheduleShare.coach_id.in_(scoped))
    rows = (await db.execute(stmt)).scalars().all()
    return [_share_out(item) for item in rows]


@share_router.post("", response_model=ScheduleShareOut)
async def create_share(
    inp: ScheduleShareIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> ScheduleShareOut:
    if user.role == RoleEnum.COACH:
        target_coach = user.id
    else:
        target_coach = inp.coach_id or user.id
        if not scope_allows(scoped, target_coach):
            raise HTTPException(status_code=403, detail="不能分享该教练的课表")
    if await db.get(User, target_coach) is None:
        raise HTTPException(status_code=404, detail="教练不存在")
    if inp.venue_id:
        venue = await db.get(Venue, inp.venue_id)
        if venue is None:
            raise HTTPException(status_code=404, detail="场馆不存在")
    item = ScheduleShare(
        token=secrets.token_urlsafe(32),
        coach_id=target_coach,
        venue_id=inp.venue_id,
        created_by=user.id,
    )
    db.add(item)
    await db.flush()
    loaded = (
        await db.execute(
            select(ScheduleShare)
            .options(selectinload(ScheduleShare.coach), selectinload(ScheduleShare.venue))
            .where(ScheduleShare.id == item.id)
        )
    ).scalar_one()
    return _share_out(loaded)


@share_router.delete("/{share_id}", status_code=204)
async def revoke_share(
    share_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> Response:
    item = await db.get(ScheduleShare, share_id)
    if item is None or not scope_allows(scoped, item.coach_id):
        raise HTTPException(status_code=404, detail="分享不存在")
    if item.revoked_at is None:
        item.revoked_at = datetime.now()
        await db.flush()
    return Response(status_code=204)


# ======= 免登录只读课表 =======
@public_router.get("/{token}", response_model=PublicScheduleOut)
async def public_schedule(
    token: str,
    response: Response,
    from_at: Optional[str] = Query(None, alias="from"),
    to_at: Optional[str] = Query(None, alias="to"),
    db: AsyncSession = Depends(get_db),
) -> PublicScheduleOut:
    share = (
        await db.execute(
            select(ScheduleShare)
            .options(selectinload(ScheduleShare.coach), selectinload(ScheduleShare.venue))
            .where(ScheduleShare.token == token)
        )
    ).scalar_one_or_none()
    if share is None or share.revoked_at is not None:
        raise HTTPException(status_code=410, detail="分享链接已失效")

    start, end = _parse_range(from_at, to_at)
    stmt = select(Schedule).options(selectinload(Schedule.student)).where(
        Schedule.coach_id == share.coach_id,
        Schedule.start_at >= start,
        Schedule.start_at < end,
        Schedule.status != ScheduleStatusEnum.CANCELLED,
    )
    if share.venue_id:
        stmt = stmt.where(Schedule.venue_id == share.venue_id)
    rows = (await db.execute(stmt.order_by(Schedule.start_at.asc()))).scalars().all()

    def mask(name: Optional[str]) -> Optional[str]:
        if not name:
            return None
        return name[0] + "*"

    response.headers["Cache-Control"] = "no-store"
    return PublicScheduleOut(
        venue_name=share.venue.name if share.venue else None,
        coach_name=share.coach.name,
        from_at=start,
        to_at=end,
        lessons=[
            PublicScheduleLesson(
                start_at=item.start_at,
                title=item.title,
                stroke=item.stroke.value if item.stroke else None,
                student_name=mask(item.student.name if item.student else None),
                status=item.status.value,
            )
            for item in rows
        ],
    )
