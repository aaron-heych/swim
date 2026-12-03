"""用户管理：系统管理员管理全部账号；教练负责人只能管理自己团队的教练。"""

from __future__ import annotations

import secrets
import string
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.deps import get_current_user
from ...core.security import hash_password
from ...db.models import RoleEnum, User
from ...db.session import get_db
from .auth import _profile
from .schemas import UserCreate, UserCreatedOut, UserProfile, UserUpdate

router = APIRouter()

MANAGER_ROLES = (RoleEnum.SYSTEM_ADMIN, RoleEnum.HEAD_COACH)


async def _random_username(db: AsyncSession, prefix: str) -> str:
    for _ in range(20):
        candidate = f"{prefix}{secrets.randbelow(9000) + 1000}"
        exists = (
            await db.execute(select(User.id).where(User.username == candidate))
        ).scalar_one_or_none()
        if not exists:
            return candidate
    return f"{prefix}{secrets.token_hex(4)}"


def _random_password() -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(8))


def _can_manage(actor: User, target: User) -> bool:
    if actor.role == RoleEnum.SYSTEM_ADMIN:
        return True
    if actor.role == RoleEnum.HEAD_COACH:
        return target.role == RoleEnum.COACH and target.manager_id == actor.id
    return False


@router.get("", response_model=List[UserProfile])
async def list_users(
    role: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> List[UserProfile]:
    if user.role == RoleEnum.SYSTEM_ADMIN:
        stmt = select(User)
    elif user.role == RoleEnum.HEAD_COACH:
        stmt = select(User).where(
            or_(User.id == user.id, User.manager_id == user.id)
        )
    else:
        raise HTTPException(status_code=403, detail="无权查看账号列表")
    if role:
        try:
            stmt = stmt.where(User.role == RoleEnum(role))
        except ValueError:
            raise HTTPException(status_code=400, detail="无效 role")
    stmt = stmt.order_by(User.created_at.desc())
    rows = (await db.execute(stmt)).scalars().all()
    return [await _profile(db, item) for item in rows]


@router.post("", response_model=UserCreatedOut, status_code=status.HTTP_201_CREATED)
async def create_user(
    inp: UserCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> UserCreatedOut:
    if user.role not in MANAGER_ROLES:
        raise HTTPException(status_code=403, detail="无权创建账号")
    if user.role == RoleEnum.HEAD_COACH and inp.role != "COACH":
        raise HTTPException(status_code=403, detail="教练负责人只能创建教练账号")

    role = RoleEnum(inp.role)
    username = (inp.username or "").strip()
    if not username:
        username = await _random_username(
            db, "coach" if role == RoleEnum.COACH else role.value.lower()[:5]
        )
    exists = (
        await db.execute(select(User.id).where(User.username == username))
    ).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=400, detail="用户名已存在")

    password = inp.password or _random_password()
    manager_id = inp.manager_id
    default_venue_id = inp.venue_id
    if user.role == RoleEnum.HEAD_COACH:
        manager_id = user.id
        default_venue_id = inp.venue_id or user.default_venue_id

    created = User(
        username=username,
        password_hash=hash_password(password),
        name=inp.name,
        role=role,
        phone=inp.phone,
        venue=inp.venue,
        manager_id=manager_id,
        default_venue_id=default_venue_id,
    )
    db.add(created)
    await db.flush()
    return UserCreatedOut(
        user=await _profile(db, created),
        username=username,
        initial_password=password,
    )


@router.patch("/{user_id}", response_model=UserProfile)
async def update_user(
    user_id: str,
    inp: UserUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> UserProfile:
    target = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if target is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    if not _can_manage(user, target):
        raise HTTPException(status_code=403, detail="无权修改该账号")

    data = inp.model_dump(exclude_unset=True)
    if user.role == RoleEnum.HEAD_COACH:
        # 负责人不能改角色、归属与用户名
        for key in ("role", "manager_id", "username"):
            data.pop(key, None)

    if data.get("username") and data["username"] != target.username:
        exists = (
            await db.execute(
                select(User.id).where(
                    User.username == data["username"], User.id != target.id
                )
            )
        ).scalar_one_or_none()
        if exists:
            raise HTTPException(status_code=400, detail="用户名已存在")
    if "role" in data and data["role"]:
        new_role = RoleEnum(data["role"])
        if target.role == RoleEnum.SYSTEM_ADMIN and new_role != RoleEnum.SYSTEM_ADMIN:
            admin_count = (
                await db.execute(
                    select(func.count()).select_from(User).where(
                        User.role == RoleEnum.SYSTEM_ADMIN
                    )
                )
            ).scalar_one()
            if admin_count <= 1:
                raise HTTPException(status_code=400, detail="至少保留一个系统管理员")
        data["role"] = new_role
    if "password" in data:
        password = data.pop("password")
        if password:
            target.password_hash = hash_password(password)
    for key, value in data.items():
        setattr(target, key, value)
    await db.flush()
    return await _profile(db, target)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    current: User = Depends(get_current_user),
) -> Response:
    target = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if target is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    if target.id == current.id:
        raise HTTPException(status_code=400, detail="不能删除自己")
    if not _can_manage(current, target):
        raise HTTPException(status_code=403, detail="无权删除该账号")
    if target.role == RoleEnum.SYSTEM_ADMIN:
        admin_count = (
            await db.execute(
                select(func.count()).select_from(User).where(
                    User.role == RoleEnum.SYSTEM_ADMIN
                )
            )
        ).scalar_one()
        if admin_count <= 1:
            raise HTTPException(status_code=400, detail="至少保留一个系统管理员")
    await db.delete(target)
    return Response(status_code=204)
