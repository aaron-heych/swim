"""系统设置：系统名称与 Logo（读取公开，写入仅系统管理员）。"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ...core.config import get_settings
from ...core.deps import require_role
from ...db.models import AppSetting, RoleEnum
from ...db.session import get_db
from .schemas import SettingsOut, SettingsUpdate

router = APIRouter()

DEFAULT_SITE_NAME = "SVA 游泳教练分析平台"
ALLOWED_LOGO_EXT = {".png", ".jpg", ".jpeg", ".webp", ".svg"}
ALLOWED_GUIDE_VIDEO_EXT = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
MAX_GUIDE_VIDEO_BYTES = 100 * 1024 * 1024  # 100MB
GUIDE_STROKES = {"FREESTYLE", "BREASTSTROKE", "BACKSTROKE", "BUTTERFLY"}
GUIDE_VIEWS = {"above", "below"}
GUIDE_KINDS = {"correct", "wrong"}
GUIDE_STROKE_LABELS = {
    "FREESTYLE": "自由泳",
    "BREASTSTROKE": "蛙泳",
    "BACKSTROKE": "仰泳",
    "BUTTERFLY": "蝶泳",
}
GUIDE_VIEW_LABELS = {"above": "水上机位", "below": "水下机位"}
GUIDE_KIND_LABELS = {"correct": "正确示范", "wrong": "错误示范"}


def _guide_default_title(stroke: str, view: str, kind: str) -> str:
    return f"{GUIDE_STROKE_LABELS[stroke]} · {GUIDE_VIEW_LABELS[view]} · {GUIDE_KIND_LABELS[kind]}"


def _validate_guide_slot(stroke: str, view: str, kind: str) -> None:
    if stroke not in GUIDE_STROKES:
        raise HTTPException(status_code=400, detail="不支持的泳姿")
    if view not in GUIDE_VIEWS:
        raise HTTPException(status_code=400, detail="不支持的机位")
    if kind not in GUIDE_KINDS:
        raise HTTPException(status_code=400, detail="不支持的示范类型")


def _local_upload_file(url: Optional[str]) -> Optional[Path]:
    """把 /files/uploads/... 映射回磁盘路径，并限制在上传目录内。"""
    prefix = "/files/uploads/"
    if not url or not url.startswith(prefix):
        return None
    upload_root = get_settings().upload_path.resolve()
    target = (upload_root / url[len(prefix):]).resolve()
    if upload_root == target or upload_root in target.parents:
        return target
    return None


async def _read_guide_examples(db: AsyncSession) -> dict:
    item = await db.get(AppSetting, "guide_examples")
    if item is None or not item.value:
        return {}
    try:
        data = json.loads(item.value)
    except (json.JSONDecodeError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def _parse_guide_examples(raw: Optional[str]) -> Optional[dict]:
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return None
    return data if isinstance(data, dict) else None


async def _read_settings(db: AsyncSession) -> SettingsOut:
    rows = (await db.execute(select(AppSetting))).scalars().all()
    values = {item.key: item.value for item in rows}
    return SettingsOut(
        site_name=values.get("site_name") or DEFAULT_SITE_NAME,
        logo_url=values.get("logo_url") or None,
        guide_examples=_parse_guide_examples(values.get("guide_examples")),
    )


async def _upsert(db: AsyncSession, key: str, value: str | None) -> None:
    item = await db.get(AppSetting, key)
    if item is None:
        db.add(AppSetting(key=key, value=value))
    else:
        item.value = value


@router.get("/public", response_model=SettingsOut)
async def public_settings(db: AsyncSession = Depends(get_db)) -> SettingsOut:
    return await _read_settings(db)


@router.get("", response_model=SettingsOut, dependencies=[Depends(require_role(RoleEnum.SYSTEM_ADMIN))])
async def get_settings_api(db: AsyncSession = Depends(get_db)) -> SettingsOut:
    return await _read_settings(db)


@router.patch("", response_model=SettingsOut, dependencies=[Depends(require_role(RoleEnum.SYSTEM_ADMIN))])
async def update_settings(inp: SettingsUpdate, db: AsyncSession = Depends(get_db)) -> SettingsOut:
    data = inp.model_dump(exclude_unset=True)
    if "site_name" in data:
        name = (data["site_name"] or "").strip()
        await _upsert(db, "site_name", name or DEFAULT_SITE_NAME)
    if "logo_url" in data:
        await _upsert(db, "logo_url", data["logo_url"] or None)
    if "guide_examples" in data:
        ge = data["guide_examples"]
        await _upsert(
            db, "guide_examples",
            json.dumps(ge, ensure_ascii=False) if ge else None,
        )
    await db.flush()
    return await _read_settings(db)


@router.post("/logo", response_model=SettingsOut, dependencies=[Depends(require_role(RoleEnum.SYSTEM_ADMIN))])
async def upload_logo(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> SettingsOut:
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_LOGO_EXT:
        raise HTTPException(status_code=400, detail="Logo 仅支持 png / jpg / jpeg / webp / svg")
    s = get_settings()
    save_dir = s.upload_path / "branding"
    save_dir.mkdir(parents=True, exist_ok=True)
    fname = f"logo_{uuid.uuid4().hex}{ext}"
    save_path = save_dir / fname
    with save_path.open("wb") as dst:
        dst.write(await file.read())
    url = f"/files/uploads/branding/{fname}"
    await _upsert(db, "logo_url", url)
    await db.flush()
    return await _read_settings(db)


@router.post(
    "/guide-examples",
    response_model=SettingsOut,
    dependencies=[Depends(require_role(RoleEnum.SYSTEM_ADMIN))],
)
async def upload_guide_example(
    stroke: str = Form(...),
    view: str = Form(...),
    kind: str = Form(...),
    title: str = Form(""),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> SettingsOut:
    _validate_guide_slot(stroke, view, kind)
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_GUIDE_VIDEO_EXT:
        raise HTTPException(status_code=400, detail="示例视频仅支持 mp4 / mov / avi / mkv / webm")

    save_dir = get_settings().upload_path / "branding" / "guide"
    save_dir.mkdir(parents=True, exist_ok=True)
    fname = f"{stroke.lower()}_{view}_{kind}_{uuid.uuid4().hex}{ext}"
    save_path = save_dir / fname

    size = 0
    try:
        with save_path.open("wb") as dst:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_GUIDE_VIDEO_BYTES:
                    raise HTTPException(status_code=400, detail="示例视频不能超过 100MB")
                dst.write(chunk)
    except HTTPException:
        save_path.unlink(missing_ok=True)
        raise

    examples = await _read_guide_examples(db)
    by_view = examples.setdefault(stroke, {}).setdefault(view, {})
    previous = by_view.get(kind)
    by_view[kind] = {
        "url": f"/files/uploads/branding/guide/{fname}",
        "title": title.strip()[:64] or _guide_default_title(stroke, view, kind),
        "size": size,
    }
    if isinstance(previous, dict):
        old_path = _local_upload_file(previous.get("url"))
        if old_path and old_path != save_path:
            old_path.unlink(missing_ok=True)

    await _upsert(db, "guide_examples", json.dumps(examples, ensure_ascii=False))
    await db.flush()
    return await _read_settings(db)


@router.delete(
    "/guide-examples",
    response_model=SettingsOut,
    dependencies=[Depends(require_role(RoleEnum.SYSTEM_ADMIN))],
)
async def delete_guide_example(
    stroke: str,
    view: str,
    kind: str,
    db: AsyncSession = Depends(get_db),
) -> SettingsOut:
    _validate_guide_slot(stroke, view, kind)
    examples = await _read_guide_examples(db)
    by_view = examples.get(stroke, {})
    entry = by_view.get(view, {}).pop(kind, None)
    if isinstance(entry, dict):
        old_path = _local_upload_file(entry.get("url"))
        if old_path:
            old_path.unlink(missing_ok=True)
    if not by_view.get(view):
        by_view.pop(view, None)
    if not by_view:
        examples.pop(stroke, None)

    await _upsert(
        db, "guide_examples",
        json.dumps(examples, ensure_ascii=False) if examples else None,
    )
    await db.flush()
    return await _read_settings(db)
