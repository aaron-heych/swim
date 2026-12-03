"""工作台汇总：学员统计、未来两周课表、近期报名 / 在训学员。"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ...core.deps import get_current_user, scoped_coach_ids
from ...db.models import (
    RoleEnum,
    Schedule,
    ScheduleStatusEnum,
    Student,
    StudentStatusEnum,
    User,
)
from ...db.session import get_db
from .schemas import DashboardSummaryOut, RecentStudentOut
from .schedules import _schedule_out

router = APIRouter()


@router.get("/summary", response_model=DashboardSummaryOut)
async def summary(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    scoped: Optional[list[str]] = Depends(scoped_coach_ids),
) -> DashboardSummaryOut:
    student_filter = [Student.coach_id.in_(scoped)] if scoped is not None else []

    total = (
        await db.execute(select(func.count()).select_from(Student).where(*student_filter))
    ).scalar_one()
    learning = (
        await db.execute(
            select(func.count())
            .select_from(Student)
            .where(*student_filter, Student.status == StudentStatusEnum.LEARNING)
        )
    ).scalar_one()

    recent_stmt = (
        select(Student)
        .options(selectinload(Student.venue), selectinload(Student.coach))
        .where(*student_filter)
    )
    if user.role in (RoleEnum.HEAD_COACH, RoleEnum.SYSTEM_ADMIN):
        recent_stmt = recent_stmt.where(Student.status == StudentStatusEnum.LEARNING)
        recent_stmt = recent_stmt.order_by(Student.created_at.desc(), Student.id.desc()).limit(50)
    else:
        recent_stmt = recent_stmt.order_by(Student.created_at.desc(), Student.id.desc()).limit(5)
    recent_rows = (await db.execute(recent_stmt)).scalars().all()

    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    schedule_filter = [Schedule.coach_id.in_(scoped)] if scoped is not None else []
    upcoming_stmt = (
        select(Schedule)
        .options(
            selectinload(Schedule.coach),
            selectinload(Schedule.venue),
            selectinload(Schedule.student),
        )
        .where(
            *schedule_filter,
            Schedule.start_at >= today_start,
            Schedule.start_at < today_start + timedelta(days=14),
            Schedule.status != ScheduleStatusEnum.CANCELLED,
        )
        .order_by(Schedule.start_at.asc())
    )
    upcoming_rows = (await db.execute(upcoming_stmt)).scalars().all()
    today_lessons = sum(
        1 for item in upcoming_rows
        if item.start_at < today_start + timedelta(days=1)
    )

    coach_count = None
    if user.role == RoleEnum.SYSTEM_ADMIN:
        coach_count = (
            await db.execute(
                select(func.count()).select_from(User).where(User.role == RoleEnum.COACH)
            )
        ).scalar_one()
    elif user.role == RoleEnum.HEAD_COACH:
        coach_count = (
            await db.execute(
                select(func.count()).select_from(User).where(
                    User.role == RoleEnum.COACH, User.manager_id == user.id
                )
            )
        ).scalar_one()

    return DashboardSummaryOut(
        learning_students=learning,
        total_students=total,
        today_lessons=today_lessons,
        coach_count=coach_count,
        recent_students=[
            RecentStudentOut(
                id=item.id,
                name=item.name,
                birth_date=item.birth_date,
                status=item.status.value if item.status else "LEARNING",
                coach_name=item.coach.name if item.coach else None,
                venue_name=item.venue.name if item.venue else None,
                created_at=item.created_at,
            )
            for item in recent_rows
        ],
        upcoming_schedule=[_schedule_out(item) for item in upcoming_rows],
    )
