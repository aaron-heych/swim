"""登录 / 注册 / me。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.deps import get_current_user
from ...core.security import create_token, hash_password, verify_password
from ...db.models import User, Venue
from ...db.session import get_db
from .schemas import LoginIn, PasswordChangeIn, ProfileUpdate, TokenOut, UserProfile

router = APIRouter()


async def _profile(db: AsyncSession, user: User) -> UserProfile:
    venue_name = None
    if user.default_venue_id:
        venue = await db.get(Venue, user.default_venue_id)
        venue_name = venue.name if venue else None
    manager_name = None
    if user.manager_id:
        manager = await db.get(User, user.manager_id)
        manager_name = manager.name if manager else None
    return UserProfile(
        id=user.id,
        username=user.username,
        name=user.name,
        role=user.role.value,
        phone=user.phone,
        venue=user.venue,
        default_venue_id=user.default_venue_id,
        default_venue_name=venue_name,
        manager_id=user.manager_id,
        manager_name=manager_name,
    )


@router.post("/login", response_model=TokenOut)
async def login(inp: LoginIn, db: AsyncSession = Depends(get_db)) -> TokenOut:
    result = await db.execute(
        select(User).where(User.username == inp.username)
    )
    user = result.scalar_one_or_none()
    if user is None or not verify_password(inp.password, user.password_hash):
        raise HTTPException(status_code=401, detail="账号或密码错误")
    from ...core.config import get_settings
    token = create_token(user.id, user.role.value)
    return TokenOut(token=token, expires_in=get_settings().jwt_expire_hours * 3600)


@router.get("/me", response_model=UserProfile)
async def me(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> UserProfile:
    return await _profile(db, user)


@router.patch("/me", response_model=UserProfile)
async def update_me(
    inp: ProfileUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> UserProfile:
    if "default_venue_id" in inp.model_fields_set:
        venue_id = inp.default_venue_id
        if venue_id:
            venue = await db.get(Venue, venue_id)
            if venue is None:
                raise HTTPException(status_code=404, detail="场馆不存在")
            if not venue.is_active:
                raise HTTPException(status_code=400, detail="该场馆已停用")
        user.default_venue_id = venue_id
        if venue_id and user.role.value == "HEAD_COACH":
            # 负责人建馆后，团队成员未指定场馆的自动归入该馆。
            await db.execute(
                update(User)
                .where(User.manager_id == user.id, User.default_venue_id.is_(None))
                .values(default_venue_id=venue_id)
            )
        await db.flush()
    return await _profile(db, user)


@router.post("/password")
async def change_password(
    inp: PasswordChangeIn,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    if not verify_password(inp.old_password, user.password_hash):
        raise HTTPException(status_code=400, detail="原密码不正确")
    if inp.old_password == inp.new_password:
        raise HTTPException(status_code=400, detail="新密码不能与原密码相同")
    user.password_hash = hash_password(inp.new_password)
    await db.flush()
    return {"ok": True}
