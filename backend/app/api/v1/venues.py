"""场馆（健身房 / 游泳馆）：全平台共享，教练可新增，总教练可维护。"""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.deps import get_current_user, require_role
from ...db.models import RoleEnum, Schedule, User, Venue, VenueKindEnum
from ...db.session import get_db
from .schemas import VenueIn, VenueOut, VenueUpdate

router = APIRouter()


async def _ensure_unique_name(db: AsyncSession, name: str, exclude_id: Optional[str] = None) -> None:
    stmt = select(Venue.id).where(func.lower(Venue.name) == name.lower())
    if exclude_id:
        stmt = stmt.where(Venue.id != exclude_id)
    if (await db.execute(stmt)).scalar_one_or_none():
        raise HTTPException(status_code=409, detail=f"场馆「{name}」已存在")


@router.get("", response_model=List[VenueOut])
async def list_venues(
    include_inactive: bool = False,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> List[VenueOut]:
    stmt = select(Venue)
    if not include_inactive:
        stmt = stmt.where(Venue.is_active.is_(True))
    stmt = stmt.order_by(Venue.is_active.desc(), Venue.name.asc())
    rows = (await db.execute(stmt)).scalars().all()
    return [VenueOut.model_validate(item) for item in rows]


@router.post("", response_model=VenueOut)
async def create_venue(
    inp: VenueIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> VenueOut:
    await _ensure_unique_name(db, inp.name)
    venue = Venue(
        name=inp.name,
        kind=VenueKindEnum(inp.kind),
        address=inp.address,
        note=inp.note,
        created_by=user.id,
    )
    db.add(venue)
    await db.flush()
    await db.refresh(venue)
    return VenueOut.model_validate(venue)


@router.patch("/{venue_id}", response_model=VenueOut)
async def update_venue(
    venue_id: str,
    inp: VenueUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role(RoleEnum.SYSTEM_ADMIN, RoleEnum.HEAD_COACH)),
) -> VenueOut:
    venue = await db.get(Venue, venue_id)
    if venue is None:
        raise HTTPException(status_code=404, detail="场馆不存在")
    if inp.name is not None:
        await _ensure_unique_name(db, inp.name, exclude_id=venue_id)
        venue.name = inp.name
    if inp.kind is not None:
        venue.kind = VenueKindEnum(inp.kind)
    if inp.address is not None:
        venue.address = inp.address
    if inp.note is not None:
        venue.note = inp.note
    if inp.is_active is not None:
        venue.is_active = inp.is_active
    await db.flush()
    await db.refresh(venue)
    return VenueOut.model_validate(venue)


@router.delete("/{venue_id}", status_code=204)
async def delete_venue(
    venue_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role(RoleEnum.SYSTEM_ADMIN, RoleEnum.HEAD_COACH)),
) -> Response:
    venue = await db.get(Venue, venue_id)
    if venue is None:
        raise HTTPException(status_code=404, detail="场馆不存在")
    used = (
        await db.execute(select(Schedule.id).where(Schedule.venue_id == venue_id).limit(1))
    ).scalar_one_or_none()
    if used:
        raise HTTPException(status_code=409, detail="该场馆已有排课记录，请改为停用")
    await db.delete(venue)
    return Response(status_code=204)
