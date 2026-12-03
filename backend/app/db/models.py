"""ORM 模型。

Role 分两级（HEAD_COACH / COACH），教练之间的隔离靠业务表里的 owner_id / coach_id 外键。
枚举值与 Prisma schema 保持同构方便对照迁移。
"""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _id() -> str:
    return uuid.uuid4().hex


def _now() -> datetime:
    return datetime.utcnow()


class Base(DeclarativeBase):
    pass


# ======= 枚举 =======
class RoleEnum(str, enum.Enum):
    SYSTEM_ADMIN = "SYSTEM_ADMIN"   # 系统管理员：全平台账号、系统设置与公共模板
    HEAD_COACH = "HEAD_COACH"       # 教练负责人：本馆 / 本团队的学员、课表与教练
    COACH = "COACH"                 # 一线教练：只能看自己学员 / 自己上传的视频


class GenderEnum(str, enum.Enum):
    MALE = "MALE"
    FEMALE = "FEMALE"
    OTHER = "OTHER"


class StrokeEnum(str, enum.Enum):
    FREESTYLE = "FREESTYLE"
    BREASTSTROKE = "BREASTSTROKE"
    BACKSTROKE = "BACKSTROKE"
    BUTTERFLY = "BUTTERFLY"
    MIXED = "MIXED"


class TemplateVisibilityEnum(str, enum.Enum):
    PUBLIC = "PUBLIC"     # 总教练发布的标准库，所有教练可见
    PRIVATE = "PRIVATE"   # 教练私有


class AnalysisStatusEnum(str, enum.Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    DONE = "DONE"
    FAILED = "FAILED"


class VenueKindEnum(str, enum.Enum):
    GYM = "GYM"       # 健身房
    POOL = "POOL"     # 游泳馆


class StudentStatusEnum(str, enum.Enum):
    LEARNING = "LEARNING"       # 学习中
    GRADUATED = "GRADUATED"     # 已结业


class ScheduleStatusEnum(str, enum.Enum):
    SCHEDULED = "SCHEDULED"     # 已排课
    DONE = "DONE"               # 已完成
    CANCELLED = "CANCELLED"     # 已取消


# ======= 用户 =======
class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    phone: Mapped[str] = mapped_column(String(32), unique=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(64))
    role: Mapped[RoleEnum] = mapped_column(
        Enum(RoleEnum), default=RoleEnum.COACH, index=True
    )
    avatar_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    venue: Mapped[str | None] = mapped_column(String(128), nullable=True)
    default_venue_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("venues.id", ondelete="SET NULL"), nullable=True
    )
    manager_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    presets_seeded: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

    students: Mapped[list["Student"]] = relationship(back_populates="coach")
    videos: Mapped[list["Video"]] = relationship(back_populates="coach")
    analysis_runs: Mapped[list["AnalysisRun"]] = relationship(back_populates="coach")
    templates: Mapped[list["Template"]] = relationship(back_populates="author")
    default_venue: Mapped[Optional["Venue"]] = relationship(foreign_keys=[default_venue_id])


# ======= 学员档案 =======
class Student(Base):
    __tablename__ = "students"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    coach_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)  # 隔离字段
    name: Mapped[str] = mapped_column(String(64))
    gender: Mapped[GenderEnum | None] = mapped_column(Enum(GenderEnum), nullable=True)
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    guardian_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    guardian_relation: Mapped[str | None] = mapped_column(String(32), nullable=True)
    guardian_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    height: Mapped[float | None] = mapped_column(Float, nullable=True)
    weight: Mapped[float | None] = mapped_column(Float, nullable=True)
    venue_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("venues.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[StudentStatusEnum] = mapped_column(
        Enum(StudentStatusEnum), default=StudentStatusEnum.LEARNING, index=True
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 结课：评语、课程与奖状留档
    graduated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    graduation_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    graduation_course: Mapped[str | None] = mapped_column(String(128), nullable=True)
    certificate_pdf_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

    coach: Mapped[User] = relationship(back_populates="students")
    venue: Mapped[Optional["Venue"]] = relationship(foreign_keys=[venue_id])
    videos: Mapped[list["Video"]] = relationship(back_populates="student")
    analysis_runs: Mapped[list["AnalysisRun"]] = relationship(back_populates="student")


# ======= 视频（原始上传） =======
class Video(Base):
    __tablename__ = "videos"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    coach_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)      # 隔离字段
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), index=True)
    title: Mapped[str] = mapped_column(String(128))
    file_path: Mapped[str] = mapped_column(String(512))    # 服务器上的物理路径
    url: Mapped[str] = mapped_column(String(512))          # 对外访问 URL
    thumbnail_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    duration_sec: Mapped[int | None] = mapped_column(Integer, nullable=True)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    stroke: Mapped[StrokeEnum | None] = mapped_column(Enum(StrokeEnum), nullable=True)
    sex: Mapped[str | None] = mapped_column(String(16), nullable=True)     # male/female
    source: Mapped[str | None] = mapped_column(String(32), nullable=True)  # 学员上传 / 教练上传 / 模板
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    coach: Mapped[User] = relationship(back_populates="videos")
    student: Mapped[Student] = relationship(back_populates="videos")
    analysis_runs: Mapped[list["AnalysisRun"]] = relationship(back_populates="video")


# ======= 分析运行记录（一次跑视频 = 一条） =======
class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    coach_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)      # 隔离字段
    video_id: Mapped[str] = mapped_column(ForeignKey("videos.id"), index=True)
    student_id: Mapped[str] = mapped_column(ForeignKey("students.id"), index=True)

    stroke: Mapped[StrokeEnum] = mapped_column(Enum(StrokeEnum))
    sex: Mapped[str] = mapped_column(String(16))

    # 状态 + 耗时
    status: Mapped[AnalysisStatusEnum] = mapped_column(
        Enum(AnalysisStatusEnum), default=AnalysisStatusEnum.PENDING, index=True
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_sec: Mapped[float | None] = mapped_column(Float, nullable=True)

    # 产出：骨架序列 + 指标 + 诊断
    landmarks_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    metrics_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    findings_json: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    targets_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    # 对比：如果这次 run 是 "黄金对比" 触发的，记录模板或基线 run
    compare_type: Mapped[str | None] = mapped_column(String(16), nullable=True)  # self/template
    compare_run_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    template_id: Mapped[str | None] = mapped_column(ForeignKey("templates.id"), nullable=True)

    # 报告
    report_pdf_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    annotated_video_url: Mapped[str | None] = mapped_column(String(512), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    coach: Mapped[User] = relationship(back_populates="analysis_runs")
    video: Mapped[Video] = relationship(back_populates="analysis_runs")
    student: Mapped[Student] = relationship(back_populates="analysis_runs")

    @property
    def has_landmarks(self) -> bool:
        return bool(self.landmarks_path)


# ======= 标准模板（教练可上传自己的示范视频；总教练发布 PUBLIC 标准库） =======
class Template(Base):
    __tablename__ = "templates"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    author_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)      # 隔离字段
    name: Mapped[str] = mapped_column(String(128))
    stroke: Mapped[StrokeEnum] = mapped_column(Enum(StrokeEnum))
    sex: Mapped[str] = mapped_column(String(16))
    visibility: Mapped[TemplateVisibilityEnum] = mapped_column(
        Enum(TemplateVisibilityEnum), default=TemplateVisibilityEnum.PUBLIC
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    course_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    # 如果是"有模板视频"的标准库，存视频 + 预计算好的 landmarks / metrics
    video_id: Mapped[str | None] = mapped_column(ForeignKey("videos.id"), nullable=True)
    video_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    landmarks_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    metrics_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    author: Mapped[User] = relationship(back_populates="templates")

    @property
    def has_landmarks(self) -> bool:
        return bool(self.landmarks_path)

    @property
    def video_url(self) -> str | None:
        if not self.video_path:
            return None
        from ..core.config import get_settings

        try:
            rel = Path(self.video_path).resolve().relative_to(
                get_settings().upload_path.resolve()
            )
        except (ValueError, OSError):
            return None
        return f"/files/uploads/{rel.as_posix()}"


# ======= 标准参考视频的关键动作标注 =======
class TemplateKeyframe(Base):
    __tablename__ = "template_keyframes"
    __table_args__ = (
        UniqueConstraint("template_id", "phase", "kind", name="uq_template_keyframe_slot"),
        Index("ix_template_keyframes_template", "template_id"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    template_id: Mapped[str] = mapped_column(
        ForeignKey("templates.id", ondelete="CASCADE"), nullable=False
    )
    phase: Mapped[str] = mapped_column(String(16))          # EXTENSION/CATCH/PUSH/BREATH/POSTURE
    kind: Mapped[str] = mapped_column(String(16), default="correct")  # correct / wrong
    timestamp_sec: Mapped[float] = mapped_column(Float)
    frame_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    image_path: Mapped[str] = mapped_column(String(512))
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    drills_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    targets_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    angles_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    feature_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

    @property
    def image_url(self) -> str | None:
        if not self.image_path:
            return None
        from ..core.config import get_settings

        try:
            rel = Path(self.image_path).resolve().relative_to(
                get_settings().upload_path.resolve()
            )
        except (ValueError, OSError):
            return None
        return f"/files/uploads/{rel.as_posix()}"

    @property
    def targets(self) -> dict | None:
        return self.targets_json

    @property
    def angles(self) -> dict | None:
        return self.angles_json

    @property
    def feature(self) -> dict | None:
        return self.feature_json


# ======= 场馆（健身房 / 游泳馆） =======
class Venue(Base):
    __tablename__ = "venues"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    name: Mapped[str] = mapped_column(String(128))
    kind: Mapped[VenueKindEnum] = mapped_column(
        Enum(VenueKindEnum), default=VenueKindEnum.POOL
    )
    address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


# ======= 课表：按小时一节 =======
class Schedule(Base):
    __tablename__ = "schedules"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    coach_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    venue_id: Mapped[str] = mapped_column(
        ForeignKey("venues.id", ondelete="RESTRICT"), index=True
    )
    student_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("students.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title: Mapped[str] = mapped_column(String(128))
    stroke: Mapped[Optional[StrokeEnum]] = mapped_column(Enum(StrokeEnum), nullable=True)
    start_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=60)
    status: Mapped[ScheduleStatusEnum] = mapped_column(
        Enum(ScheduleStatusEnum), default=ScheduleStatusEnum.SCHEDULED, index=True
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    coach: Mapped[User] = relationship(foreign_keys=[coach_id])
    venue: Mapped[Venue] = relationship(foreign_keys=[venue_id])
    student: Mapped[Optional[Student]] = relationship(foreign_keys=[student_id])


# ======= 课表只读分享 =======
class ScheduleShare(Base):
    __tablename__ = "schedule_shares"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_id)
    token: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    coach_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    venue_id: Mapped[Optional[str]] = mapped_column(
        ForeignKey("venues.id", ondelete="SET NULL"), nullable=True
    )
    created_by: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    coach: Mapped[User] = relationship(foreign_keys=[coach_id])
    venue: Mapped[Optional[Venue]] = relationship(foreign_keys=[venue_id])


# ======= 系统设置（键值对：系统名称 / Logo 等） =======
class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)
