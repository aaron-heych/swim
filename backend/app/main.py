"""FastAPI 入口：组装路由、CORS、静态文件、生命周期。"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .core.config import get_settings
from .api.v1 import api_router


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(
        title="游泳教练分析平台 (SVA)",
        version="1.0.0",
        description="基于 MediaPipe 姿态分析 + 教练诊断 + 金标准对比",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix="/api/v1")

    # 静态：视频 / landmarks / PDF 报告 直接通过 URL 访问
    app.mount("/files/uploads", StaticFiles(directory=str(s.upload_path)), name="uploads")
    app.mount("/files/landmarks", StaticFiles(directory=str(s.landmarks_path)), name="landmarks")
    app.mount("/files/reports", StaticFiles(directory=str(s.reports_path)), name="reports")

    @app.get("/healthz")
    async def healthz() -> dict:
        return {"ok": True}

    return app


app = create_app()
