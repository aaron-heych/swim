# 学员、视频分析与课程模板改造计划

## Context

当前存在四类问题：

1. 上传与分析割裂，已有分析记录实际停留在 `PENDING` 且无错误信息。后端后台任务复用请求级 `AsyncSession`，请求结束后的 commit/close 可能先于任务执行；重型 MediaPipe 计算还直接运行在事件循环中。
2. 学员列表不能直接上传视频或查看该学员历史；独立上传页需要手动再次触发分析，也无法直观看到每个视频的问题。
3. 学员响应丢失电话、家长电话等已有字段，创建时忽略出生日期，缺少年龄和完整校验。
4. 当前模板只有泳姿、性别、描述和示范视频，没有课程目标与课时内容。旧版 `prisma/seed.ts` 已有蛙泳 10 课底稿，可复用并补齐达标标准。

目标是形成“学员（会员）查询/建档 → 对学员上传并自动解析 → 查看每个视频的问题 → 按课程模板教学”的闭环，同时保持教练数据隔离。

## 实施方案

### 1. 修复分析状态与自动解析

- 在 `backend/app/api/v1/analysis.py` 使用 FastAPI `BackgroundTasks`，任务只接收 `run_id`，不再传请求级 session 或 ORM 对象。
- 在 `backend/app/services/analyzer.py` 内通过 `get_factory()` 创建独立会话：先提交 `RUNNING`，再用 `asyncio.to_thread` 执行 MediaPipe、指标和诊断计算，最后提交 `DONE`；任何异常都回滚并持久化 `FAILED/error`。
- `AnalysisRunOut` 增加 `error`，前端能显示失败原因并提供“重新解析”。
- 上传组件成功后自动调用现有 `/analysis/trigger`，不需要再次点击；上传时必填泳姿，性别按学员档案默认且可修改。状态按 `待解析 → 解析中 → 完成/失败` 展示并轮询终态。
- 新迁移把当前遗留的非终态记录标为 `FAILED`，错误说明为“服务升级导致任务中断，请重新解析”，不伪造分析结果。

### 2. 学员一览、查询与视频历史

- `backend/app/api/v1/students.py` 增加学员详情 GET 和 `keyword` 查询，按姓名、本人手机号、家长手机号模糊匹配；继续强制教练作用域，总教练保留 `coach_id` 筛选，默认 `created_at DESC`。
- `frontend/src/views/coach/Students.vue` 增加查询框、创建时间、年龄和完整联系方式；每行提供“上传视频”“视频历史”“编辑”。总教练现有包装页自动复用相同能力。
- 新增可复用的 `VideoUploadDialog`：学员列表行内固定学员，独立 `Videos.vue` 保留学员选择，两处共用上传、自动分析和状态反馈。
- 新增学员视频历史抽屉：复用现有 `/videos?student_id=` 与 `/analysis/runs?student_id=`，展示上传时间、标题、泳姿、最新状态、评分、失败原因；完成记录列出该视频最新诊断问题，并可进入分析详情和生成报告。

### 3. 细化学员档案

- 新档字段：姓名、性别、出生日期、自动计算年龄、本人手机号、家长姓名、家长关系、家长电话、身高、体重、备注。
- 采用推荐规则：新建时本人手机号和出生日期必填；未满 18 岁时家长姓名、家长电话必填，成年学员家长信息选填。手机号统一去空格并校验大陆手机号格式。
- 分离 `StudentIn` 与全可选的 `StudentUpdate`，`StudentOut` 返回完整档案及动态 `age`；编辑存量档案时要求补全缺失必填项，不填入虚假数据。
- Alembic 将 `birth_date` 规范为 Date、增加 `guardian_relation`，当前手机号无空值后设为 NOT NULL；出生日期允许存量旧记录暂时为空并显示“待补全”。

### 4. 课程模板与蛙泳 10 课

- `Template` 增加 `course_json` JSONB，结构包含适用对象、总课时、结课目标，以及 `lessons[]`：`order/title/objective/content/drills/pass_standard`。创建接口校验课号连续、标题/目标/内容非空。
- 复用 `prisma/seed.ts` 的 10 课顺序：水中适应与憋气、漂浮与蹬壁滑行、蛙泳腿分解、蛙泳腿配合滑行、蛙泳手臂、无换气完整配合、蛙泳换气、换气强化与节奏、完整蛙泳 25 米、巩固与考核。
- 参照高校游泳大纲的“熟悉水性→腿部→手臂→呼吸→配合→考核”进阶，以及 Swim England 的 10 米/25 米阶段成果，为每课补充具体练习与可观察达标标准。结课目标写为“在安全保障下独立连续蛙泳 25 米，手腿换气节奏基本完整；未达标者获得针对性复习建议”，不承诺必然达标。
- 后端种子改为按账号、模板名称分别幂等处理，不再因已有用户而整体跳过；由总教练发布一个 PUBLIC“零基础蛙泳 10 课”。
- `Templates.vue` 列表显示课时数和结课目标，详情抽屉完整展示每课内容、练习及达标标准；新增模板支持结构化课时录入。示范视频与 landmarks 仍作为可选的动作对比资料，原有 PUBLIC/PRIVATE 与作者权限不变。

## 关键文件

- 后端：`app/api/v1/{analysis,students,schemas,templates}.py`、`app/services/analyzer.py`、`app/db/models.py`、`app/scripts/seed.py`、新增 Alembic revision。
- 前端：`src/views/coach/{Students,Videos,Templates}.vue`、`src/components/{VideoUploadDialog,StudentVideosDrawer}.vue`、`src/api/client.ts`；总教练页面复用教练组件。
- 内容底稿：`prisma/seed.ts`（只读复用，不修改旧 Next.js 模块）。

## 验证

1. 执行 Alembic 迁移和种子两次，确认字段、10 课 PUBLIC 模板及幂等性。
2. 教练新建成年/未成年学员，验证手机号、年龄、家长校验；验证关键词查询、创建时间倒序及跨教练不可查。
3. 从学员行和独立上传页分别上传，复用当前已上传的真实视频重新解析，确认请求不被阻塞、状态最终为 DONE 或带明确原因的 FAILED，不再无故停留 PENDING。
4. 对 DONE 记录检查逐视频问题、分析详情、PDF 生成与下载；确认教练只见自己的数据，总教练可查看全部。
5. 浏览器验证教练和总教练页面，并执行前端 `npm run build`、后端导入/接口冒烟检查。

## 参考资料

- 南京理工大学游泳教学大纲：https://tyb.njust.edu.cn/_t1079/66/a0/c8702a157344/page.htm
- 安徽农业大学《游泳》教学大纲：https://tyb.ahau.edu.cn/info/1107/4437.htm
- Swim England Learn to Swim Stage 1–7：https://www.swimming.org/learntoswim/swim-england-learn-to-swim-awards-1-7/
