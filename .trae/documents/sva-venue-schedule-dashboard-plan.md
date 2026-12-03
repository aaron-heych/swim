# 场馆、课表与工作台改造计划

## Context

当前平台只有学员、视频、分析和模板，无法回答“教练在哪里上课、今天有什么课、多少学员在学、新学员是谁”。教练拍摄动作视频也没有统一规范，导致大量视频骨架识别率极低（现有 3 条记录有效帧仅 0.6%–11.5%），分析结果不可用。

本次改造建立“场馆 → 学员 → 按小时课表 → 工作台统计”的日常运营闭环，并补充拍摄规范，减少无效上传。

已确认的决策：

- 学员“学习中 / 已结业”由教练手动标记。
- 任何教练都可以新增场馆，全平台共享；总教练可停用。
- 课表支持后台编辑、打印导出和免登录只读分享链接（可撤销）。
- 拍摄规范页同时使用 SVG 机位示意图和 AI 实景风格图。

## 数据模型与迁移

新增一个 Alembic revision `venue_schedule_001`，`down_revision = "student_course_001"`。

- `venues`：`id / name / kind(GYM|POOL) / address / note / is_active / created_by / created_at`；`lower(name)` 唯一索引，重名返回 409。
- `users`：新增 `default_venue_id`（FK `venues.id`，ON DELETE SET NULL）。保留旧 `venue` 字符串字段，不做数据搬迁。
- `students`：新增 `venue_id`（FK，SET NULL）、`status`（`LEARNING` / `GRADUATED`，默认 `LEARNING`）；索引 `(coach_id, status)`。
- `schedules`：`id / coach_id / venue_id / student_id(可空) / title / start_at / duration_minutes(固定 60) / status(SCHEDULED|DONE|CANCELLED) / note / created_at`。
  - 时间使用本地时间（Asia/Shanghai，无夏令时），API 校验分钟和秒为 0。
  - 部分唯一索引 `(coach_id, start_at) WHERE status <> 'CANCELLED'` 防同一教练同一小时重复排课。
  - 索引 `(venue_id, start_at)`、`(coach_id, start_at)`。
- `schedule_shares`：`id / token / coach_id / venue_id(可空) / created_by / created_at / revoked_at`；`token` 唯一，使用 `secrets.token_urlsafe(32)`，撤销只写 `revoked_at`，不复用。

## 后端 API

新增模块并在 [__init__.py](file:///d:/workspace/sva/backend/app/api/v1/__init__.py) 注册：

- `venues.py`
  - `GET /venues?include_inactive=`：登录可见。
  - `POST /venues`：任何登录用户可新增，`name` 去空格后按小写判重，重复 409。
  - `PATCH /venues/{id}`：仅 `HEAD_COACH`，可改名、停用；删除时若被学员/课表引用返回 409，提示停用。
- `schedules.py`
  - `GET /schedules?from=&to=&venue_id=&coach_id=`：左闭右开区间，最长 90 天；`COACH` 强制 `coach_id=自己`，`HEAD_COACH` 可筛选。
  - `POST /schedules`、`PATCH /schedules/{id}`、`DELETE /schedules/{id}`：教练只能操作自己的课；总教练可指定 `coach_id`。撞点返回 409。
  - `POST /schedule-shares`、`GET /schedule-shares`、`DELETE /schedule-shares/{id}`：创建/列出/撤销分享。
  - 公开端点 `GET /public/schedules/{token}?from=&to=`：无鉴权；仅返回场馆名、教练显示名、时段、状态、标题和脱敏学员名（如“张*”）；绝不返回手机号、家长信息、出生日期、备注；撤销或无效返回 410；响应加 `Cache-Control: no-store`。
- `dashboard.py`
  - `GET /dashboard/summary`：`{learning_students, total_students, today_lessons, recent_students[5], coach_count?}`；`COACH` 自动隔离，`HEAD_COACH` 额外返回教练数。
- `auth.py` 增加 `PATCH /auth/me`：本人设置 `default_venue_id`；`UserProfile` 返回 `default_venue_id`、`default_venue_name`。
- `students.py`：列表增加 `status`、`venue_id` 筛选；创建/更新支持 `status`、`venue_id`，未传场馆时默认使用教练的 `default_venue_id`；返回 `venue_name`、`status`。
- 上传限制：前端在上传前校验单文件 ≤500MB；后端格式白名单保持 `mp4/mov/avi/mkv/webm`。iPhone HEVC 在规范页明确提示改为“兼容性最佳（H.264）”。

## 前端页面

- 路由与菜单（菜单由 [Layout.vue](file:///d:/workspace/sva/frontend/src/views/Layout.vue) 读取路由 meta 自动生成）：
  - `/coach/schedule`、`/head/schedule`：课表。
  - `/coach/guide`、`/head/guide`：拍摄规范。
  - `/share/schedule/:token`：公开只读课表，`meta.public`，不套后台 Layout。
- `views/coach/Schedule.vue`（总教练复用）：
  - 顶部选择场馆（默认取本人 `default_venue_id`，可切换并设为默认）、周切换、总教练额外显示教练筛选。
  - 7 天 × 小时（07:00–22:00）网格，点击空格新建，点击已有课程编辑/取消。
  - 新建/编辑弹窗：学员（可选）、标题、日期、整点开始时间、状态、备注。
  - “导出打印”（`window.print()` + 打印样式）、“分享课表”（选择场馆 → 生成链接 → 复制 / 撤销）。
- `views/ShareSchedule.vue`：免登录只读周课表，展示场馆、教练、时段、学员脱敏名，无编辑入口。
- `views/coach/ShootingGuide.vue`（总教练复用）：
  - 自由泳、蛙泳、仰泳、蝶泳四张卡片：机位 SVG 示意图 + AI 实景图（使用规定的 text_to_image 接口）。
  - 视频规范：全身入画、水面无反光、镜头水平、侧面 45°、10–60 秒、1080p、H.264 优先、≤500MB、支持 mp4/mov/avi/mkv/webm。
  - 照片规范：正面全身、侧面、关键动作定格，JPG/PNG/HEIC，光线充足。
  - iPhone 提示：“设置 → 相机 → 格式 → 兼容性最佳”。
- `views/coach/Students.vue`：新增场馆列、状态列；筛选“学习中 / 已结业 / 全部”和场馆；表单增加场馆、状态；行内支持“结业 / 复学”。
- `views/coach/Dashboard.vue`：改为“学习中 / 全部学员”（如 5/100）、近期报名（建档时间倒序前 5）、今日课表（默认场馆）、保留视频与分析统计。
- `views/head_coach/Dashboard.vue`：学习中/全部学员、教练数、今日课程数、近期报名，保留教练排行榜。
- `views/head_coach/Users.vue`：教练列表增加默认场馆列（可选展示）。
- `api/client.ts`：补充 `venues`、`schedules`、`shares`、`dashboard.summary`、`auth.updateMe` 方法。
- 上传弹窗增加格式/大小提示与 500MB 前校验。

## 实施顺序

1. 迁移 + 模型 + venues/profile/students 字段与筛选。
2. schedules、分享、公开端点、dashboard summary。
3. 课表页、公开页、场馆管理、学员页改造。
4. 工作台改造 + 拍摄规范页 + 上传提示。
5. 迁移与种子、接口冒烟、前端构建、浏览器验证。

## 验证

- `alembic upgrade head` 后确认新表、索引、`default_venue_id`、`students.status`；重复执行 seed 无副作用。
- API：重名场馆 409；学员状态计数与筛选；同一教练同一小时排课 409；跨场馆查询正确；公开链接不含任何电话/家长字段，撤销后 410。
- 前端：`npm run build` 通过；浏览器验证教练建课、切换场馆、设为默认、打印预览、分享链接在无登录标签页打开；总教练可看全部课表并按教练筛选；工作台 5/100 计数与近期报名排序正确；拍摄规范页四泳姿图示与格式说明可见。
- 清理验收产生的场馆、课表、分享记录。

## 关键文件

- 后端：[models.py](file:///d:/workspace/sva/backend/app/db/models.py)、[schemas.py](file:///d:/workspace/sva/backend/app/api/v1/schemas.py)、`app/api/v1/{venues,schedules,dashboard}.py`、[students.py](file:///d:/workspace/sva/backend/app/api/v1/students.py)、[__init__.py](file:///d:/workspace/sva/backend/app/api/v1/__init__.py)、新 Alembic revision。
- 前端：[router/index.ts](file:///d:/workspace/sva/frontend/src/router/index.ts)、[client.ts](file:///d:/workspace/sva/frontend/src/api/client.ts)、`views/coach/{Schedule,ShootingGuide}.vue`、`views/ShareSchedule.vue`、[Dashboard.vue](file:///d:/workspace/sva/frontend/src/views/coach/Dashboard.vue)、[Students.vue](file:///d:/workspace/sva/frontend/src/views/coach/Students.vue)、[Layout.vue](file:///d:/workspace/sva/frontend/src/views/Layout.vue)。
