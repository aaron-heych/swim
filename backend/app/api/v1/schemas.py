"""Pydantic schemas（统一放在一个文件，避免循环 import）。"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


# ==== Auth ====
class LoginIn(BaseModel):
    username: str
    password: str


class TokenOut(BaseModel):
    token: str
    token_type: str = "bearer"
    expires_in: int


class UserProfile(BaseModel):
    id: str
    username: str
    name: str
    role: str
    phone: Optional[str] = None
    venue: Optional[str] = None
    default_venue_id: Optional[str] = None
    default_venue_name: Optional[str] = None
    manager_id: Optional[str] = None
    manager_name: Optional[str] = None

    class Config:
        from_attributes = True


class ProfileUpdate(BaseModel):
    default_venue_id: Optional[str] = None


class PasswordChangeIn(BaseModel):
    old_password: str
    new_password: str = Field(min_length=6)


# ==== Users (admin / head_coach) ====
class UserCreate(BaseModel):
    username: Optional[str] = None
    password: Optional[str] = Field(default=None, min_length=6)
    name: str
    role: Literal["SYSTEM_ADMIN", "HEAD_COACH", "COACH"] = "COACH"
    phone: Optional[str] = None
    venue: Optional[str] = None
    venue_id: Optional[str] = None
    manager_id: Optional[str] = None


class UserUpdate(BaseModel):
    name: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = Field(default=None, min_length=6)
    phone: Optional[str] = None
    venue: Optional[str] = None
    role: Optional[Literal["SYSTEM_ADMIN", "HEAD_COACH", "COACH"]] = None
    manager_id: Optional[str] = None


class UserCreatedOut(BaseModel):
    user: "UserProfile"
    username: str
    initial_password: Optional[str] = None


# ==== Students ====
def _age_from_birth(birth_date: Optional[date]) -> Optional[int]:
    if birth_date is None:
        return None
    today = date.today()
    return today.year - birth_date.year - (
        (today.month, today.day) < (birth_date.month, birth_date.day)
    )


def _valid_phone(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    normalized = re.sub(r"\s+", "", value)
    if not re.fullmatch(r"1[3-9]\d{9}", normalized):
        raise ValueError("请输入有效的 11 位大陆手机号")
    return normalized


class StudentIn(BaseModel):
    name: str
    gender: Optional[Literal["MALE", "FEMALE", "OTHER"]] = None
    birth_date: date
    phone: str
    guardian_name: Optional[str] = None
    guardian_relation: Optional[str] = None
    guardian_phone: Optional[str] = None
    height: Optional[float] = Field(default=None, gt=0)
    weight: Optional[float] = Field(default=None, gt=0)
    venue_id: Optional[str] = None
    status: Literal["LEARNING", "GRADUATED"] = "LEARNING"
    note: Optional[str] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("姓名不能为空")
        return value

    @field_validator("birth_date")
    @classmethod
    def validate_birth_date(cls, value: date) -> date:
        if value > date.today():
            raise ValueError("出生日期不能晚于今天")
        if _age_from_birth(value) > 120:
            raise ValueError("请核对出生日期")
        return value

    @field_validator("phone", "guardian_phone")
    @classmethod
    def validate_phone(cls, value: Optional[str]) -> Optional[str]:
        return _valid_phone(value)


class StudentUpdate(BaseModel):
    name: Optional[str] = None
    gender: Optional[Literal["MALE", "FEMALE", "OTHER"]] = None
    birth_date: Optional[date] = None
    phone: Optional[str] = None
    guardian_name: Optional[str] = None
    guardian_relation: Optional[str] = None
    guardian_phone: Optional[str] = None
    height: Optional[float] = Field(default=None, gt=0)
    weight: Optional[float] = Field(default=None, gt=0)
    venue_id: Optional[str] = None
    status: Optional[Literal["LEARNING", "GRADUATED"]] = None
    note: Optional[str] = None

    @field_validator("phone", "guardian_phone")
    @classmethod
    def validate_phone(cls, value: Optional[str]) -> Optional[str]:
        return _valid_phone(value)


class StudentOut(BaseModel):
    id: str
    coach_id: str
    coach_name: Optional[str] = None
    name: str
    gender: Optional[str] = None
    birth_date: Optional[date] = None
    age: Optional[int] = None
    phone: str
    guardian_name: Optional[str] = None
    guardian_relation: Optional[str] = None
    guardian_phone: Optional[str] = None
    height: Optional[float] = None
    weight: Optional[float] = None
    venue_id: Optional[str] = None
    venue_name: Optional[str] = None
    status: str = "LEARNING"
    note: Optional[str] = None
    graduated_at: Optional[datetime] = None
    graduation_comment: Optional[str] = None
    graduation_course: Optional[str] = None
    certificate_url: Optional[str] = None
    created_at: datetime

    @model_validator(mode="after")
    def set_age(self):
        self.age = _age_from_birth(self.birth_date)
        return self


class GraduateIn(BaseModel):
    comment: str = Field(min_length=1, max_length=600)
    course: Optional[str] = Field(default=None, max_length=128)
    graduated_at: Optional[date] = None

    @field_validator("comment")
    @classmethod
    def validate_comment(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("结课评语不能为空")
        return value

    @field_validator("course")
    @classmethod
    def validate_course(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = value.strip()
        return value or None


# ==== Videos ====
class VideoOut(BaseModel):
    id: str
    coach_id: str
    student_id: str
    title: str
    url: str
    thumbnail_url: Optional[str] = None
    duration_sec: Optional[int] = None
    width: Optional[int] = None
    height: Optional[int] = None
    stroke: Optional[str] = None
    sex: Optional[str] = None
    note: Optional[str] = None
    created_at: datetime


class VideoUpdate(BaseModel):
    title: Optional[str] = None
    stroke: Optional[str] = None
    sex: Optional[str] = None
    note: Optional[str] = None


# ==== Analysis ====
class AnalysisTrigger(BaseModel):
    video_id: str
    stroke: Literal["FREESTYLE", "BREASTSTROKE", "BACKSTROKE", "BUTTERFLY", "MIXED"]
    sex: Literal["male", "female"]
    sample_fps: Optional[float] = 15.0


class AnalysisRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: str
    video_id: str
    stroke: str
    sex: str
    status: str
    score: Optional[int] = None
    summary: Optional[str] = None
    metrics: Optional[Dict[str, Any]] = Field(default=None, validation_alias="metrics_json")
    findings: Optional[List[Dict[str, Any]]] = Field(default=None, validation_alias="findings_json")
    targets: Optional[Dict[str, Any]] = Field(default=None, validation_alias="targets_json")
    error: Optional[str] = None
    duration_sec: Optional[float] = None
    compare_type: Optional[str] = None
    has_landmarks: bool = False
    created_at: datetime


class CompareTrigger(BaseModel):
    run_id: str
    template_id: Optional[str] = None        # 模板叠加
    baseline_run_id: Optional[str] = None   # 前后对比（学员自己）


# ==== Templates ====
class TemplateLessonIn(BaseModel):
    order: int = Field(ge=1)
    title: str
    objective: str
    content: str
    drills: List[str] = Field(min_length=1)
    pass_standard: str

    @field_validator("title", "objective", "content", "pass_standard")
    @classmethod
    def validate_lesson_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("课时内容不能为空")
        return value

    @field_validator("drills")
    @classmethod
    def validate_drills(cls, value: List[str]) -> List[str]:
        drills = [item.strip() for item in value if item.strip()]
        if not drills:
            raise ValueError("每节课至少填写一个练习")
        return drills


class CoursePlanIn(BaseModel):
    audience: str
    final_goal: str
    lessons: List[TemplateLessonIn] = Field(min_length=1)

    @field_validator("audience", "final_goal")
    @classmethod
    def validate_course_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("课程说明不能为空")
        return value

    @model_validator(mode="after")
    def validate_lesson_order(self):
        expected = list(range(1, len(self.lessons) + 1))
        if [lesson.order for lesson in self.lessons] != expected:
            raise ValueError("课号必须从 1 开始连续排列")
        return self


class TemplateIn(BaseModel):
    name: str
    stroke: Literal["FREESTYLE", "BREASTSTROKE", "BACKSTROKE", "BUTTERFLY", "MIXED"]
    sex: Literal["male", "female"]
    visibility: Literal["PUBLIC", "PRIVATE"] = "PRIVATE"
    description: Optional[str] = None
    course_json: Optional[CoursePlanIn] = None


class TemplateOut(BaseModel):
    id: str
    author_id: str
    author_name: Optional[str] = None
    name: str
    stroke: str
    sex: str
    visibility: str
    description: Optional[str] = None
    course_json: Optional[Dict[str, Any]] = None
    video_id: Optional[str] = None
    video_url: Optional[str] = None
    has_landmarks: bool = False
    created_at: datetime


class TemplateUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    course_json: Optional[CoursePlanIn] = None


class TemplateKeyframeIn(BaseModel):
    phase: Literal["EXTENSION", "CATCH", "PUSH", "BREATH", "POSTURE"]
    kind: Literal["correct", "wrong"] = "correct"
    timestamp_sec: float = Field(ge=0)
    notes: Optional[str] = None
    drills_text: Optional[str] = None
    targets: Optional[Dict[str, Any]] = None


class TemplateKeyframeUpdate(BaseModel):
    notes: Optional[str] = None
    drills_text: Optional[str] = None
    targets: Optional[Dict[str, Any]] = None


class TemplateKeyframeOut(BaseModel):
    id: str
    template_id: str
    phase: str
    kind: str
    timestamp_sec: float
    image_url: Optional[str] = None
    notes: Optional[str] = None
    drills_text: Optional[str] = None
    targets: Optional[Dict[str, Any]] = None
    angles: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class ReferenceOptionOut(BaseModel):
    id: str
    name: str
    stroke: str
    sex: str
    visibility: str
    keyframe_count: int = 0


# ==== System settings ====
class SettingsOut(BaseModel):
    site_name: str
    logo_url: Optional[str] = None
    # 拍摄规范示例视频：{泳姿: {above/below: {correct/wrong: {url, title}}}}
    guide_examples: Optional[Dict[str, Any]] = None


class SettingsUpdate(BaseModel):
    site_name: Optional[str] = Field(default=None, max_length=64)
    logo_url: Optional[str] = None
    guide_examples: Optional[Dict[str, Any]] = None


# ==== Reports ====
class ReportOut(BaseModel):
    run_id: str
    pdf_url: Optional[str] = None
    summary: str
    findings: List[Dict[str, Any]]
    score: Optional[int] = None


# ==== Venues ====
class VenueIn(BaseModel):
    name: str
    kind: Literal["GYM", "POOL"] = "POOL"
    address: Optional[str] = None
    note: Optional[str] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("场馆名称不能为空")
        if len(value) > 128:
            raise ValueError("场馆名称过长")
        return value


class VenueUpdate(BaseModel):
    name: Optional[str] = None
    kind: Optional[Literal["GYM", "POOL"]] = None
    address: Optional[str] = None
    note: Optional[str] = None
    is_active: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("场馆名称不能为空")
        return value


class VenueOut(BaseModel):
    id: str
    name: str
    kind: str
    address: Optional[str] = None
    note: Optional[str] = None
    is_active: bool = True
    created_at: datetime

    class Config:
        from_attributes = True


# ==== Schedules ====
class ScheduleIn(BaseModel):
    venue_id: str
    student_id: Optional[str] = None
    coach_id: Optional[str] = None
    title: str
    stroke: Optional[Literal["FREESTYLE", "BREASTSTROKE", "BACKSTROKE", "BUTTERFLY", "MIXED"]] = None
    start_at: datetime
    status: Literal["SCHEDULED", "DONE", "CANCELLED"] = "SCHEDULED"
    note: Optional[str] = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("课程标题不能为空")
        return value

    @field_validator("start_at")
    @classmethod
    def validate_hour_slot(cls, value: datetime) -> datetime:
        if value.minute or value.second or value.microsecond:
            raise ValueError("课表以整点小时为单位，分钟和秒必须为 0")
        return value


class ScheduleUpdate(BaseModel):
    venue_id: Optional[str] = None
    student_id: Optional[str] = None
    coach_id: Optional[str] = None
    title: Optional[str] = None
    stroke: Optional[Literal["FREESTYLE", "BREASTSTROKE", "BACKSTROKE", "BUTTERFLY", "MIXED"]] = None
    start_at: Optional[datetime] = None
    status: Optional[Literal["SCHEDULED", "DONE", "CANCELLED"]] = None
    note: Optional[str] = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("课程标题不能为空")
        return value

    @field_validator("start_at")
    @classmethod
    def validate_hour_slot(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is not None and (value.minute or value.second or value.microsecond):
            raise ValueError("课表以整点小时为单位，分钟和秒必须为 0")
        return value


class ScheduleOut(BaseModel):
    id: str
    coach_id: str
    coach_name: Optional[str] = None
    venue_id: str
    venue_name: Optional[str] = None
    student_id: Optional[str] = None
    student_name: Optional[str] = None
    title: str
    stroke: Optional[str] = None
    start_at: datetime
    duration_minutes: int = 60
    status: str
    note: Optional[str] = None
    created_at: datetime


# ==== Schedule shares ====
class ScheduleShareIn(BaseModel):
    venue_id: Optional[str] = None
    coach_id: Optional[str] = None


class ScheduleShareOut(BaseModel):
    id: str
    token: str
    coach_id: str
    coach_name: Optional[str] = None
    venue_id: Optional[str] = None
    venue_name: Optional[str] = None
    created_at: datetime
    revoked_at: Optional[datetime] = None


class PublicScheduleLesson(BaseModel):
    start_at: datetime
    title: str
    stroke: Optional[str] = None
    student_name: Optional[str] = None
    status: str


class PublicScheduleOut(BaseModel):
    venue_name: Optional[str] = None
    coach_name: str
    from_at: datetime
    to_at: datetime
    lessons: List[PublicScheduleLesson]


# ==== Dashboard ====
class RecentStudentOut(BaseModel):
    id: str
    name: str
    birth_date: Optional[date] = None
    status: str
    coach_name: Optional[str] = None
    venue_name: Optional[str] = None
    created_at: datetime


class DashboardSummaryOut(BaseModel):
    learning_students: int
    total_students: int
    today_lessons: int
    coach_count: Optional[int] = None
    recent_students: List[RecentStudentOut]
    upcoming_schedule: List[ScheduleOut]
