"""API v1 路由汇总。"""

from fastapi import APIRouter

from . import (
    auth,
    users,
    students,
    videos,
    analysis,
    templates,
    reports,
    venues,
    schedules,
    dashboard,
    settings,
)

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["鉴权"])
api_router.include_router(users.router, prefix="/users", tags=["用户管理 (管理员/负责人)"])
api_router.include_router(students.router, prefix="/students", tags=["学员档案"])
api_router.include_router(videos.router, prefix="/videos", tags=["视频上传"])
api_router.include_router(analysis.router, prefix="/analysis", tags=["姿态分析"])
api_router.include_router(templates.router, prefix="/templates", tags=["标准模板"])
api_router.include_router(reports.router, prefix="/reports", tags=["体检报告"])
api_router.include_router(venues.router, prefix="/venues", tags=["场馆"])
api_router.include_router(schedules.router, prefix="/schedules", tags=["课表"])
api_router.include_router(schedules.share_router, prefix="/schedule-shares", tags=["课表分享"])
api_router.include_router(schedules.public_router, prefix="/public/schedules", tags=["公开课表"])
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["工作台"])
api_router.include_router(settings.router, prefix="/settings", tags=["系统设置"])
