"""FastAPI 依赖注入：鉴权 + 角色门禁 + 教练数据隔离。

数据隔离核心：需要教练隔离的业务表（students / videos / analysis_runs / templates PRIVATE）
都存一个 owner_id 或 coach_id 指向 User.id。

- SYSTEM_ADMIN → 返回 None，不限制（全平台）
- HEAD_COACH（教练负责人）→ 返回 [自己] + 自己创建的教练
- COACH → 返回 [自己]

`scoped_coach_ids` 返回 None 表示"不过滤"，否则用 `column.in_(ids)` 过滤。
"""

from __future__ import annotations

from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import models
from ..db.session import get_db

bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer),
    db: AsyncSession = Depends(get_db),
) -> models.User:
    if creds is None or creds.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未登录",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        from .security import decode_token
        payload = decode_token(creds.credentials)
    except Exception:
        raise HTTPException(status_code=401, detail="Token 无效或已过期")

    user_id = payload.get("sub")
    result = await db.execute(select(models.User).where(models.User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=401, detail="账号不存在")
    return user


def require_role(*roles: models.RoleEnum):
    """返回一个 Depends：仅允许指定角色通过。"""

    async def _guard(user: models.User = Depends(get_current_user)) -> models.User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"需要角色: {[r.value for r in roles]}",
            )
        return user

    return _guard


async def scoped_coach_ids(
    db: AsyncSession = Depends(get_db),
    user: models.User = Depends(get_current_user),
) -> Optional[list[str]]:
    """返回当前用户可见的教练 id 列表；None 表示不限制（系统管理员）。"""
    if user.role == models.RoleEnum.SYSTEM_ADMIN:
        return None
    if user.role == models.RoleEnum.HEAD_COACH:
        rows = await db.execute(
            select(models.User.id).where(
                or_(models.User.id == user.id, models.User.manager_id == user.id)
            )
        )
        return list(rows.scalars().all())
    if user.role == models.RoleEnum.COACH:
        return [user.id]
    raise HTTPException(status_code=403, detail="当前角色无权访问此资源")


def scope_allows(ids: Optional[list[str]], coach_id: str) -> bool:
    return ids is None or coach_id in ids
