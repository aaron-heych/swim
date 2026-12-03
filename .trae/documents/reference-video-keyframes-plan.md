# 标准参考视频 + 关键动作标注 实施方案

## Context（为什么做）

当前“关键动作截图”完全依赖后端按肘角/躯干角自动猜阶段，容易把“高肘抱水 / 水下推水 / 换气位置”标错，图与标签对不上。

用户希望改为：**教练先上传一段标准自由泳水下视频，在网页里拖到关键瞬间截帧并标注技术点，学员视频分析时自动匹配这些技术点，再与标准图并排对比。**

这样“什么算标准”由教练用截图和文字定义，系统只负责在学员视频里找最接近的动作帧，可信度和教学价值都更高。

## 总体流程

1. 教练在「课程模板库」给某个模板上传标准视频（现有能力，已自动提取 landmarks）。
2. 点「关键动作标注」→ 网页内播放视频、拖动/逐帧、叠加骨架 → 对 5 个技术点各截一张“正确示范”，可选再截一张“错误示范”，填写要点、角度目标、分解训练。
3. 学员视频分析完成后，系统按标准帧的姿态特征在学员视频中自动匹配 5 个技术点。
4. 分析详情页每个技术点显示「标准图 | 学员骨架图」，按教练目标区间评分并给出训练建议。

技术点固定 key：`EXTENSION 手臂前伸`、`CATCH 高肘抱水`、`PUSH 水下推水`、`BREATH 换气位置`、`POSTURE 整体姿态`（仰泳不生成 BREATH）。

## 一、数据模型与迁移

新增表 `template_keyframes`（[models.py](file:///d:/workspace/sva/backend/app/db/models.py)）：

- `id` String(32) PK
- `template_id` FK `templates.id` `ondelete=CASCADE`，加索引
- `phase` String(16)、`kind` String(16)（correct/wrong）
- `timestamp_sec` Float、`frame_index` Integer
- `image_path` String(512)（相对 upload 根目录）
- `notes` Text、`drills_text` Text
- `targets_json` JSONB（`{elbow:[lo,hi], torso:[lo,hi], head:[lo,hi]}`）
- `angles_json` JSONB、`feature_json` JSONB
- `created_at` / `updated_at`
- 唯一约束 `(template_id, phase, kind)`，同一槽位再次截帧即覆盖

迁移文件 `backend/alembic/versions/20261203_template_keyframes.py`，`down_revision="template_video_001"`（当前 head）。

不使用 ORM relationship：CRUD 直接查 `TemplateKeyframe`；删除模板 / 替换视频时显式删除行和磁盘图片。

## 二、后端服务（[keyframes.py](file:///d:/workspace/sva/backend/app/services/keyframes.py)）

1. 新增 `PHASE_KEYS/PHASE_LABELS` 常量，现有阶段标题与 key 对应。
2. 抽出单帧渲染辅助：按 `frame_indices` 用 `CAP_PROP_POS_FRAMES` 取帧（**不要按毫秒 seek**，避免和 15fps 采样错位），复用 `_crop_box`、`_prepare_frame`、`_render_frame`。
3. 新增 `render_template_keyframe(video_path, landmarks_path, timestamp, title, out_path) -> dict`：找最近采样帧、裁剪、绘制黄色骨架 + 青色姿态线 + 肘角 + 技术点标题，保存到 `uploads/template_keyframes/{template_id}/{phase}_{kind}.jpg`，返回实际 `timestamp_sec/frame_index/angles/feature`。
4. 现有 `_select_moments` 增加可选 `reference_features`：
   - 以标准帧 `feature_json` 为模板，对每个阶段用归一化特征距离选最小帧；
   - 权重：前伸 reach .45/elbow .30/torso .15/lift .10；抱水 lift .40/elbow .30/reach .20/torso .10；推水 behind_hip .45/elbow .25/torso .20/reach .10；换气 head_dev .45/nose_lift .30/torso .25；姿态 torso .60/count .20/双侧肘角对称 .20；
   - 左右臂两种配对取最小距离，避免左臂标准配右臂；
   - 异常帧过滤：可见点 ≥18（姿态 ≥22）、肘角 35–180、`chord ≥ 0.18*躯干长`、躯干长在序列中位数 0.5–1.8 倍内、首尾 1s 丢弃、选帧间隔 ≥0.6s；
   - 最佳距离超过阈值（约 0.35）或无标准特征时，退回现有 strict→relaxed→final 启发式。
5. `_evaluate` 增加 `reference` 参数：优先用教练 `targets_json`，未设置时用标准帧实测角度 ± 容差（肘 ±20°、躯干 ±10°、头 ±15°），再退回 `PHASE_STANDARDS`；文字拼接标准要点与分解训练。
6. `render_keyframes` 增加 `references` 与 `reference_signature`：
   - 每个 item 附加 `phase`、`reference`（url/notes/targets/angles/drills）、`wrong_reference`；
   - 缓存 `meta.json` 增加 `reference_signature`（template_id + 每条标注的 id/phase/kind/timestamp/frame_index/updated_at/notes/targets/drills 的 sha1），签名变化即重生成；`CACHE_VERSION` 升到 11。

## 三、后端 API

[schemas.py](file:///d:/workspace/sva/backend/app/api/v1/schemas.py) 新增 `TemplateKeyframeIn/Update/Out`、`ReferenceOptionOut`。

[templates.py](file:///d:/workspace/sva/backend/app/api/v1/templates.py)：

- `GET /templates/reference-options?stroke=`：返回当前用户可见、有视频+landmarks+至少一张正确标注的模板（id/name/sex/visibility/keyframe_count），预置无视频模板自然排除。
- `GET /templates/{id}/overlay`：`_can_view`；用 `cv2.VideoCapture` 读真实宽高，返回 `video_url/times/points/visibility`（长视频截断上限放宽到 6000 帧）。
- `GET /templates/{id}/keyframes`：`_can_view`；返回标注列表（含图片 URL）。
- `POST /templates/{id}/keyframes`：`_can_manage`；校验 phase/kind/timestamp；渲染标准图、算 angles/feature，按 `(template_id, phase, kind)` upsert，删除旧图。
- `PATCH /templates/{id}/keyframes/{kid}`：`_can_manage`；仅更新 notes/drills/targets（图片标题不变，无需重渲染）。
- `DELETE /templates/{id}/keyframes/{kid}`：删行 + 删图。
- `attach_template_video` 替换视频时：删除该模板全部标注行与 `uploads/template_keyframes/{template_id}` 目录；删除模板时同样清理。

[analysis.py](file:///d:/workspace/sva/backend/app/api/v1/analysis.py)：

- `GET /runs/{run_id}/keyframes` 增加可选 `template_id`。
- 参考模板解析顺序：显式参数（校验 `_can_view`）→ `run.template_id` → 同教练同泳姿且有正确标注的模板 → PUBLIC 有正确标注的模板；都没有则走现有逻辑。
- 读取该模板 `kind="correct"` 标注作为匹配/评分依据，`kind="wrong"` 仅随 item 返回展示。
- 参考信息与签名传给 `render_keyframes`。

## 四、前端

新增 [pose.ts](file:///d:/workspace/sva/frontend/src/utils/pose.ts)：从 `AnalysisDetail.vue` 抽出 `POSE_CONNECTIONS/drawPose/computeAngle/frameIndexAt`，两处复用。

[client.ts](file:///d:/workspace/sva/frontend/src/api/client.ts)：

- `templates.referenceOptions(stroke)`
- `templates.overlay(id)`
- `templates.keyframes(id)` / `saveKeyframe(id, data)` / `updateKeyframe(id, kid, data)` / `removeKeyframe(id, kid)`
- `analysis.keyframes(id, templateId?)`

[Templates.vue](file:///d:/workspace/sva/frontend/src/views/coach/Templates.vue)：

- 有 `video_url` 的行增加「关键动作标注」按钮（`canManage` 才显示）。
- 抽屉：视频 + canvas 骨架叠加（`videoWidth/videoHeight` 作为内部分辨率，CSS 100% 自适应）、上/下一采样帧、5 个技术点按钮。
- 点技术点 → 立即取当前时间 → 表单：正确/错误示范、文字要点、肘角/躯干角/头部目标区间（用标准帧角度预填）、分解训练 → 保存。
- 下方按技术点列出已保存图（缩略图、正确/错误标签、时间、要点），支持定位、编辑要点/目标、删除。

[AnalysisDetail.vue](file:///d:/workspace/sva/frontend/src/views/coach/AnalysisDetail.vue)：

- 关键动作卡片头部增加「对比标准模板」下拉（来自 `referenceOptions(run.stroke)`），切换即重新加载。
- 每个技术点改为「标准参考 | 学员骨架」并排；标准图下显示要点/目标区间，学员图下显示实测角度与评分；有错误示范时折叠展示；底部显示分解训练。
- 没有标准标注时保持现有单图布局。

> 本次“图上关节/连线标记”由后端在标准图上自动绘制骨架、高亮关节点和肘角标注实现，不加入手绘自由标注。

## 五、关键边界

- 模板视频替换/删除必须清理标注与磁盘图片，否则时间戳和图片全部失效。
- 缓存签名必须覆盖 PATCH 可改字段，否则评价不会刷新。
- 参考模板读取必须走 `_can_view`，防止越权使用他人私有模板。
- 标准图与学员图都做人体裁剪，展示时并排即可，不做像素叠加。

## 六、验证

1. 后端 venv：`alembic upgrade head`（当前 head 为 `template_video_001`），重启 uvicorn。
2. 用教练账号给一个非预置模板上传自由泳水下视频，确认 `GET /templates/{id}/overlay` 宽高/骨架正确。
3. 依次标注 5 个技术点（各 1 张正确，至少 1 张错误），检查标准图骨架、标题、角度。
4. 用示例学员视频 `04fee926e5d3495b897e72748cd35021` 调用 `GET /analysis/runs/{id}/keyframes?template_id=...`，确认 5 个 phase 均带 reference，图片并排所需字段齐全。
5. 修改一条标注要点，再次调用确认缓存失效并重新生成。
6. 替换模板视频，确认旧标注与图片被清理。
7. 前端 `npm run build`（含 vue-tsc）通过，浏览器走一遍上传→标注→分析对比流程。

## 关键文件

- 后端：`app/db/models.py`、`app/api/v1/templates.py`、`app/api/v1/analysis.py`、`app/api/v1/schemas.py`、`app/services/keyframes.py`、`alembic/versions/20261203_template_keyframes.py`
- 前端：`src/views/coach/Templates.vue`、`src/views/coach/AnalysisDetail.vue`、`src/api/client.ts`、`src/utils/pose.ts`
