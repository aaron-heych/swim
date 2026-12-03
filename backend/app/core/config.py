"""后端配置（pydantic-settings 自动读环境变量 + .env）。"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT = Path(__file__).resolve().parents[3]  # backend/app/core → 项目根


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 数据库
    database_url: str = Field(..., alias="DATABASE_URL")
    database_url_sync: str = Field(..., alias="DATABASE_URL_SYNC")

    # JWT
    jwt_secret: str = Field(..., alias="JWT_SECRET")
    jwt_expire_hours: int = Field(72, alias="JWT_EXPIRE_HOURS")
    jwt_algo: str = Field("HS256", alias="JWT_ALGO")

    # CORS
    cors_origins: str = Field("http://localhost:5173", alias="CORS_ORIGINS")

    # 文件
    upload_dir: str = Field("./data/uploads", alias="UPLOAD_DIR")
    landmarks_dir: str = Field("./data/landmarks", alias="LANDMARKS_DIR")
    reports_dir: str = Field("./data/reports", alias="REPORTS_DIR")

    # 种子账号
    bootstrap_admin: str = Field("admin", alias="BOOTSTRAP_ADMIN")
    bootstrap_admin_pw: str = Field("admin123", alias="BOOTSTRAP_ADMIN_PW")
    bootstrap_head_coach: str = Field("headcoach", alias="BOOTSTRAP_HEAD_COACH")
    bootstrap_head_coach_pw: str = Field("head123", alias="BOOTSTRAP_HEAD_COACH_PW")
    bootstrap_coach: str = Field("coach01", alias="BOOTSTRAP_COACH")
    bootstrap_coach_pw: str = Field("coach123", alias="BOOTSTRAP_COACH_PW")

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def upload_path(self) -> Path:
        p = Path(self.upload_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def landmarks_path(self) -> Path:
        p = Path(self.landmarks_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def reports_path(self) -> Path:
        p = Path(self.reports_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
