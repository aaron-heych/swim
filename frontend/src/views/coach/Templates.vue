<template>
  <el-card>
    <template #header>
      <div class="card-head">
        <span>课程模板库（教练私有 / 公共标准库）</span>
        <el-button type="primary" :icon="Plus" @click="openNew">新增模板</el-button>
      </div>
    </template>
    <el-table :data="list" v-loading="loading">
      <el-table-column prop="name" label="名称" min-width="180" />
      <el-table-column label="泳姿" width="90">
        <template #default="{ row }">{{ strokeText(row.stroke) }}</template>
      </el-table-column>
      <el-table-column prop="sex" label="示范性别" width="90">
        <template #default="{ row }">{{ row.sex === 'male' ? '男' : '女' }}</template>
      </el-table-column>
      <el-table-column label="课时" width="75" align="center">
        <template #default="{ row }">{{ totalLessons(row) || '-' }}</template>
      </el-table-column>
      <el-table-column label="结课目标" min-width="240" show-overflow-tooltip>
        <template #default="{ row }">{{ row.course_json?.final_goal || '尚未编写课程计划' }}</template>
      </el-table-column>
      <el-table-column prop="visibility" label="可见性" width="90">
        <template #default="{ row }">
          <el-tag :type="row.visibility === 'PUBLIC' ? 'success' : 'info'">{{ row.visibility === 'PUBLIC' ? '标准库' : '私有' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="示范视频" width="105">
        <template #default="{ row }">
          <el-tag :type="row.video_url ? 'success' : 'info'" size="small">{{ row.video_url ? '已上传' : '未上传' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="640" fixed="right">
        <template #default="{ row }">
          <el-button v-if="row.course_json" link type="primary" @click="openCourse(row)">课程详情</el-button>
          <el-button
            v-if="row.course_json"
            link
            type="primary"
            :loading="downloadingId === row.id"
            @click="downloadPdf(row)"
          >下载 PDF</el-button>
          <el-button v-if="canManage(row)" link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button v-if="row.video_url" link type="primary" @click="previewVideo(row)">查看视频</el-button>
          <el-button v-if="canManage(row) && row.video_url" link type="primary" @click="openKeyframes(row)">关键动作标注</el-button>
          <el-button v-if="canManage(row)" link type="primary" @click="uploadVideo(row)">
            {{ row.video_url ? '替换示范视频' : '上传示范视频' }}
          </el-button>
          <el-button v-if="canPublish && row.visibility !== 'PUBLIC'" link type="primary" @click="publish(row)">发布为标准</el-button>
          <el-button v-if="canManage(row)" link type="danger" @click="remove(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>
  </el-card>

  <el-dialog v-model="dialog" :title="editing ? '编辑课程模板' : '新增课程模板'" width="820px" :close-on-click-modal="false">
    <el-form :model="form" label-width="90px" class="template-form">
      <el-row :gutter="16">
        <el-col :span="12"><el-form-item label="名称" required><el-input v-model="form.name" maxlength="128" /></el-form-item></el-col>
        <el-col :span="12">
          <el-form-item label="泳姿" required>
            <el-select v-model="form.stroke" style="width: 100%" :disabled="editing">
              <el-option label="自由泳" value="FREESTYLE" />
              <el-option label="蛙泳" value="BREASTSTROKE" />
              <el-option label="仰泳" value="BACKSTROKE" />
              <el-option label="蝶泳" value="BUTTERFLY" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="示范性别" required>
            <el-radio-group v-model="form.sex" :disabled="editing">
              <el-radio-button value="male">男</el-radio-button>
              <el-radio-button value="female">女</el-radio-button>
            </el-radio-group>
          </el-form-item>
        </el-col>
        <el-col v-if="canPublish && !editing" :span="12">
          <el-form-item label="可见性">
            <el-radio-group v-model="form.visibility">
              <el-radio-button value="PRIVATE">私有</el-radio-button>
              <el-radio-button value="PUBLIC">标准库</el-radio-button>
            </el-radio-group>
          </el-form-item>
        </el-col>
      </el-row>
      <el-form-item label="模板说明"><el-input v-model="form.description" type="textarea" :rows="2" /></el-form-item>

      <el-divider content-position="left">课程计划</el-divider>
      <el-form-item label="配置课时">
        <el-switch v-model="withCourse" active-text="编写课程目标与逐课内容" />
      </el-form-item>
      <template v-if="withCourse">
        <el-form-item label="适用对象" required>
          <el-input v-model="form.course.audience" placeholder="例如：零基础或仅具基础水性的儿童或成人学员" />
        </el-form-item>
        <el-form-item label="结课目标" required>
          <el-input v-model="form.course.final_goal" type="textarea" :rows="2" placeholder="写清结课时应完成的可观察成果" />
        </el-form-item>

        <el-card v-for="(lesson, index) in courseLessons" :key="index" class="lesson-card" shadow="never">
          <template #header>
            <div class="lesson-head">
              <strong>第 {{ index + 1 }} 课</strong>
              <el-button link type="danger" :disabled="form.course.lessons.length === 1" @click="removeLesson(index)">删除课时</el-button>
            </div>
          </template>
          <el-form-item label="课时标题" required><el-input v-model="lesson.title" placeholder="例如：蛙泳腿分解" /></el-form-item>
          <el-form-item label="本课目标" required><el-input v-model="lesson.objective" type="textarea" :rows="2" /></el-form-item>
          <el-form-item label="教学内容" required><el-input v-model="lesson.content" type="textarea" :rows="2" /></el-form-item>
          <el-form-item label="练习安排" required>
            <el-input v-model="lesson.drillsText" type="textarea" :rows="3" placeholder="每行一个练习，包括组数、距离或次数" />
          </el-form-item>
          <el-form-item label="达标标准" required>
            <el-input v-model="lesson.pass_standard" type="textarea" :rows="2" placeholder="描述距离、动作质量和独立完成程度" />
          </el-form-item>
        </el-card>
        <el-button class="add-lesson" :icon="Plus" @click="addLesson">添加下一课</el-button>
      </template>
    </el-form>
    <template #footer>
      <el-button @click="dialog = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="saveTpl">保存模板</el-button>
    </template>
  </el-dialog>

  <el-drawer v-model="courseVisible" size="680px">
    <template #header>
      <div class="card-head drawer-head">
        <span>{{ selected?.name || '课程详情' }}</span>
        <el-button
          v-if="selected?.course_json"
          type="primary"
          size="small"
          :loading="downloadingId === selected?.id"
          @click="downloadPdf(selected)"
        >下载打印版 PDF</el-button>
      </div>
    </template>
    <template v-if="selected?.course_json">
      <el-descriptions :column="2" border>
        <el-descriptions-item label="泳姿">{{ strokeText(selected.stroke) }}</el-descriptions-item>
        <el-descriptions-item label="总课时">{{ totalLessons(selected) }} 课</el-descriptions-item>
        <el-descriptions-item label="适用对象" :span="2">{{ selected.course_json.audience }}</el-descriptions-item>
        <el-descriptions-item label="结课目标" :span="2">{{ selected.course_json.final_goal }}</el-descriptions-item>
      </el-descriptions>
      <p v-if="selected.description" class="course-description">{{ selected.description }}</p>
      <el-alert type="info" :closable="false" show-icon title="课程进度应根据学员水性、安全情况和实际达标情况调整。" class="course-tip" />
      <el-timeline>
        <el-timeline-item
          v-for="lesson in selected.course_json.lessons"
          :key="lesson.order"
          :timestamp="`第 ${lesson.order} 课`"
          placement="top"
          type="primary"
        >
          <el-card shadow="never">
            <template #header><strong>{{ lesson.title }}</strong></template>
            <p><b>本课目标：</b>{{ lesson.objective }}</p>
            <p><b>教学内容：</b>{{ lesson.content }}</p>
            <div>
              <b>练习安排：</b>
              <ul><li v-for="drill in lesson.drills" :key="drill">{{ drill }}</li></ul>
            </div>
            <p class="pass-standard"><b>达标标准：</b>{{ lesson.pass_standard }}</p>
          </el-card>
        </el-timeline-item>
      </el-timeline>
    </template>
  </el-drawer>

  <el-dialog v-model="videoVisible" :title="videoTitle" width="820px" destroy-on-close>
    <video v-if="videoUrl" :src="videoUrl" controls autoplay class="template-video" />
  </el-dialog>

  <el-drawer v-model="keyframeVisible" size="92%" :destroy-on-close="true" @closed="onKfClosed">
    <template #header>
      <div class="card-head drawer-head">
        <span>{{ keyframeTemplate?.name || '关键动作标注' }} · 标准动作截帧</span>
        <span class="muted">暂停在关键瞬间，点击技术点按钮保存当前帧</span>
      </div>
    </template>
    <div v-loading="kfLoading" class="kf-layout">
      <div class="kf-stage">
        <div class="kf-video-wrap">
          <video
            ref="kfVideoRef"
            :src="keyframeTemplate?.video_url"
            controls
            playsinline
            preload="metadata"
            @loadedmetadata="onKfMeta"
            @seeked="drawKfFrame"
            @timeupdate="drawKfFrame"
            @play="drawKfFrame"
          />
          <canvas ref="kfCanvasRef" class="kf-canvas" />
        </div>
        <div class="kf-toolbar">
          <el-button size="small" @click="stepKf(-1)">上一帧</el-button>
          <el-button size="small" @click="stepKf(1)">下一帧</el-button>
          <span class="muted">当前 {{ kfCurrent.toFixed(2) }}s</span>
        </div>
        <div class="kf-phases">
          <el-button
            v-for="p in phaseOptions"
            :key="p.key"
            type="primary"
            plain
            size="small"
            @click="capturePhase(p.key)"
          >用当前帧标注「{{ p.label }}」</el-button>
        </div>
      </div>

      <div class="kf-list">
        <div v-for="p in phaseOptions" :key="p.key" class="kf-group">
          <div class="kf-group-head">{{ p.label }}</div>
          <div
            v-for="item in kfList.filter(k => k.phase === p.key)"
            :key="item.id"
            class="kf-item"
          >
            <el-image
              :src="item.image_url"
              fit="contain"
              class="kf-thumb"
              preview-teleported
              :preview-src-list="[item.image_url]"
            />
            <div class="kf-item-body">
              <div>
                <el-tag size="small" :type="item.kind === 'correct' ? 'success' : 'danger'">
                  {{ item.kind === 'correct' ? '正确示范' : '错误示范' }}
                </el-tag>
                <span class="muted"> {{ Number(item.timestamp_sec).toFixed(2) }}s</span>
              </div>
              <div class="kf-notes">{{ item.notes || '未填写技术要点' }}</div>
              <div>
                <el-button link type="primary" size="small" @click="locateKf(item)">定位</el-button>
                <el-button link type="primary" size="small" @click="editKf(item)">编辑</el-button>
                <el-button link type="danger" size="small" @click="removeKf(item)">删除</el-button>
              </div>
            </div>
          </div>
          <div v-if="!kfList.some(k => k.phase === p.key)" class="muted kf-empty">尚未标注</div>
        </div>
      </div>
    </div>
  </el-drawer>

  <el-dialog
    v-model="kfFormVisible"
    :title="kfEditing ? '编辑关键动作标注' : '标注关键动作'"
    width="580px"
    append-to-body
  >
    <el-form label-width="96px">
      <el-form-item label="技术点">
        <el-select v-model="kfForm.phase" :disabled="!!kfEditing" style="width: 100%">
          <el-option v-for="p in phaseOptions" :key="p.key" :label="p.label" :value="p.key" />
        </el-select>
      </el-form-item>
      <el-form-item label="示范类型">
        <el-radio-group v-model="kfForm.kind" :disabled="!!kfEditing">
          <el-radio-button value="correct">正确示范</el-radio-button>
          <el-radio-button value="wrong">错误示范</el-radio-button>
        </el-radio-group>
      </el-form-item>
      <el-form-item label="时间点">
        <span>{{ kfCaptureTime.toFixed(2) }}s（自动匹配最近的采样帧）</span>
      </el-form-item>
      <el-form-item label="技术要点">
        <el-input
          v-model="kfForm.notes"
          type="textarea"
          :rows="3"
          placeholder="例如：肘高于手，前臂垂直向下抱水"
        />
      </el-form-item>
      <el-form-item v-if="kfForm.phase !== 'POSTURE'" label="肘角目标">
        <el-input-number v-model="kfForm.elbow_min" :min="0" :max="180" :step="5" />
        <span class="kf-sep">–</span>
        <el-input-number v-model="kfForm.elbow_max" :min="0" :max="180" :step="5" />
        <span class="muted kf-unit">度</span>
      </el-form-item>
      <el-form-item label="躯干目标">
        <el-input-number v-model="kfForm.torso_min" :min="0" :max="180" :step="5" />
        <span class="kf-sep">–</span>
        <el-input-number v-model="kfForm.torso_max" :min="0" :max="180" :step="5" />
        <span class="muted kf-unit">度</span>
      </el-form-item>
      <el-form-item v-if="kfForm.phase === 'BREATH'" label="头部目标">
        <el-input-number
          v-model="kfForm.head_min"
          :min="0"
          :max="180"
          :step="5"
          clearable
          :value-on-clear="null"
          placeholder="可留空"
        />
        <span class="kf-sep">–</span>
        <el-input-number
          v-model="kfForm.head_max"
          :min="0"
          :max="180"
          :step="5"
          clearable
          :value-on-clear="null"
          placeholder="可留空"
        />
        <span class="muted kf-unit">度</span>
      </el-form-item>
      <el-form-item label="分解训练">
        <el-input
          v-model="kfForm.drills_text"
          type="textarea"
          :rows="3"
          placeholder="例如：扶板单臂高肘抱水 4×25m；或写清训练目的"
        />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="kfFormVisible = false">取消</el-button>
      <el-button type="primary" :loading="kfSaving" @click="saveKf">保存标注</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { useAuthStore } from '../../stores/auth'
import { api } from '../../api/client'
import { computeAngle, drawPose, frameIndexAt } from '../../utils/pose'

const auth = useAuthStore()
const list = ref<any[]>([])
const loading = ref(false)
const saving = ref(false)
const dialog = ref(false)
const editing = ref(false)
const editingId = ref('')
const withCourse = ref(true)
const courseVisible = ref(false)
const selected = ref<any>(null)
const downloadingId = ref('')
const videoVisible = ref(false)
const videoUrl = ref('')
const videoTitle = ref('示范视频')

// ---- 标准动作截帧标注 ----
const keyframeVisible = ref(false)
const keyframeTemplate = ref<any>(null)
const kfOverlay = ref<any>(null)
const kfVideoRef = ref<HTMLVideoElement>()
const kfCanvasRef = ref<HTMLCanvasElement>()
const kfList = ref<any[]>([])
const kfLoading = ref(false)
const kfCurrent = ref(0)
const kfFormVisible = ref(false)
const kfEditing = ref<any>(null)
const kfSaving = ref(false)
const kfCaptureTime = ref(0)
const kfForm = reactive<any>({
  phase: 'EXTENSION', kind: 'correct', notes: '', drills_text: '',
  elbow_min: 150, elbow_max: 180, torso_min: 150, torso_max: 180,
  head_min: null, head_max: null,
})
const phaseOptions = computed(() => {
  const base = [
    { key: 'EXTENSION', label: '手臂前伸' },
    { key: 'CATCH', label: '高肘抱水' },
    { key: 'PUSH', label: '水下推水' },
    { key: 'BREATH', label: '换气位置' },
  ]
  return keyframeTemplate.value?.stroke === 'BACKSTROKE'
    ? base.filter((item) => item.key !== 'BREATH')
    : base
})

async function openKeyframes(row: any) {
  keyframeTemplate.value = row
  keyframeVisible.value = true
  kfLoading.value = true
  kfOverlay.value = null
  kfList.value = []
  try {
    const [{ data: overlay }, { data: keyframes }] = await Promise.all([
      api.templates.overlay(row.id),
      api.templates.keyframes(row.id),
    ])
    kfOverlay.value = overlay
    kfList.value = keyframes || []
  } catch {
    ElMessage.warning('标准视频关键点读取失败，请确认视频已上传完成')
  } finally {
    kfLoading.value = false
  }
}

function onKfMeta() {
  const video = kfVideoRef.value
  const canvas = kfCanvasRef.value
  if (!video || !canvas) return
  canvas.width = video.videoWidth || kfOverlay.value?.width || 1280
  canvas.height = video.videoHeight || kfOverlay.value?.height || 720
  drawKfFrame()
}

function drawKfFrame() {
  const video = kfVideoRef.value
  const canvas = kfCanvasRef.value
  const data = kfOverlay.value
  if (!video || !canvas || !data?.times?.length) return
  kfCurrent.value = video.currentTime
  const idx = frameIndexAt(data.times, video.currentTime)
  if (idx < 0) return
  drawPose(data.points[idx], data.visibility[idx], canvas)
}

function stepKf(delta: number) {
  const video = kfVideoRef.value
  const times: number[] = kfOverlay.value?.times || []
  if (!video || !times.length) return
  const idx = frameIndexAt(times, video.currentTime)
  const next = Math.max(0, Math.min(times.length - 1, idx + delta))
  video.pause()
  video.currentTime = times[next] + 0.001
}

function defaultTargets(phase: string) {
  const data = kfOverlay.value
  const video = kfVideoRef.value
  let elbow: number | null = null
  let torso: number | null = null
  if (data?.points?.length && video) {
    const idx = frameIndexAt(data.times, video.currentTime)
    if (idx >= 0) {
      const w = data.width
      const h = data.height
      const left = computeAngle(data.points[idx], data.visibility[idx], 11, 13, 15, w, h)
      const right = computeAngle(data.points[idx], data.visibility[idx], 12, 14, 16, w, h)
      const values = [left, right].filter((value): value is number => value != null)
      if (values.length) {
        elbow = (phase === 'CATCH' || phase === 'PUSH')
          ? Math.min(...values)
          : Math.max(...values)
      }
      torso = computeAngle(data.points[idx], data.visibility[idx], 11, 23, 27, w, h)
        ?? computeAngle(data.points[idx], data.visibility[idx], 12, 24, 28, w, h)
    }
  }
  const fallback = phase === 'CATCH' ? [80, 130] : phase === 'PUSH' ? [90, 150] : [150, 180]
  return {
    elbow_min: elbow == null ? fallback[0] : Math.max(0, Math.round(elbow - 20)),
    elbow_max: elbow == null ? fallback[1] : Math.min(180, Math.round(elbow + 20)),
    torso_min: torso == null ? 150 : Math.max(120, Math.round(torso - 10)),
    torso_max: torso == null ? 180 : Math.min(180, Math.round(torso + 10)),
  }
}

function capturePhase(phase: string) {
  const video = kfVideoRef.value
  if (!video) return
  video.pause()
  kfCaptureTime.value = video.currentTime
  const defaults = defaultTargets(phase)
  Object.assign(kfForm, {
    phase, kind: 'correct', notes: '', drills_text: '',
    ...defaults, head_min: null, head_max: null,
  })
  kfEditing.value = null
  kfFormVisible.value = true
}

function editKf(row: any) {
  kfCaptureTime.value = Number(row.timestamp_sec)
  const targets = row.targets || {}
  Object.assign(kfForm, {
    phase: row.phase,
    kind: row.kind,
    notes: row.notes || '',
    drills_text: row.drills_text || '',
    elbow_min: targets.elbow?.[0] ?? null,
    elbow_max: targets.elbow?.[1] ?? null,
    torso_min: targets.torso?.[0] ?? null,
    torso_max: targets.torso?.[1] ?? null,
    head_min: targets.head?.[0] ?? null,
    head_max: targets.head?.[1] ?? null,
  })
  kfEditing.value = row
  kfFormVisible.value = true
}

async function saveKf() {
  if (!keyframeTemplate.value) return
  const targets: any = {}
  if (kfForm.elbow_min != null && kfForm.elbow_max != null) {
    targets.elbow = [kfForm.elbow_min, kfForm.elbow_max]
  }
  if (kfForm.torso_min != null && kfForm.torso_max != null) {
    targets.torso = [kfForm.torso_min, kfForm.torso_max]
  }
  if (kfForm.head_min != null && kfForm.head_max != null) {
    targets.head = [kfForm.head_min, kfForm.head_max]
  }
  kfSaving.value = true
  try {
    if (kfEditing.value) {
      await api.templates.updateKeyframe(keyframeTemplate.value.id, kfEditing.value.id, {
        notes: kfForm.notes || null,
        drills_text: kfForm.drills_text || null,
        targets: Object.keys(targets).length ? targets : null,
      })
      ElMessage.success('标注已更新')
    } else {
      await api.templates.saveKeyframe(keyframeTemplate.value.id, {
        phase: kfForm.phase,
        kind: kfForm.kind,
        timestamp_sec: kfCaptureTime.value,
        notes: kfForm.notes || null,
        drills_text: kfForm.drills_text || null,
        targets: Object.keys(targets).length ? targets : null,
      })
      ElMessage.success('关键动作已保存')
    }
    kfFormVisible.value = false
    kfList.value = (await api.templates.keyframes(keyframeTemplate.value.id)).data || []
  } catch {
    // 请求错误由统一拦截器展示。
  } finally {
    kfSaving.value = false
  }
}

async function removeKf(row: any) {
  if (!keyframeTemplate.value) return
  try {
    await ElMessageBox.confirm('删除这条关键动作标注？', '提示', { type: 'warning' })
  } catch {
    return
  }
  try {
    await api.templates.removeKeyframe(keyframeTemplate.value.id, row.id)
    kfList.value = (await api.templates.keyframes(keyframeTemplate.value.id)).data || []
  } catch {}
}

function locateKf(row: any) {
  const video = kfVideoRef.value
  if (!video) return
  video.pause()
  video.currentTime = Number(row.timestamp_sec) + 0.001
}

function onKfClosed() {
  const video = kfVideoRef.value
  if (video) video.pause()
  kfOverlay.value = null
  kfList.value = []
  keyframeTemplate.value = null
}

const newLesson = () => ({ title: '', objective: '', content: '', drillsText: '', pass_standard: '' })
const form = reactive<any>({
  name: '', stroke: 'BREASTSTROKE', sex: 'male', visibility: 'PRIVATE', description: '',
  course: { audience: '', final_goal: '', lessons: [newLesson()] },
})
const courseLessons = computed<any[]>(() => form.course.lessons)

async function load() {
  loading.value = true
  try {
    list.value = (await api.templates.list()).data
  } finally {
    loading.value = false
  }
}

function openNew() {
  Object.assign(form, {
    name: '', stroke: 'BREASTSTROKE', sex: 'male',
    visibility: canPublish.value ? 'PUBLIC' : 'PRIVATE', description: '',
    course: { audience: '', final_goal: '', lessons: [newLesson()] },
  })
  editing.value = false
  editingId.value = ''
  withCourse.value = true
  dialog.value = true
}

function openEdit(row: any) {
  const course = row.course_json || { audience: '', final_goal: '', lessons: [] }
  Object.assign(form, {
    name: row.name, stroke: row.stroke, sex: row.sex,
    visibility: row.visibility, description: row.description || '',
    course: {
      audience: course.audience || '',
      final_goal: course.final_goal || '',
      lessons: (course.lessons || []).length
        ? course.lessons.map((lesson: any) => ({
            title: lesson.title,
            objective: lesson.objective,
            content: lesson.content,
            drillsText: (lesson.drills || []).join('\n'),
            pass_standard: lesson.pass_standard,
          }))
        : [newLesson()],
    },
  })
  editing.value = true
  editingId.value = row.id
  withCourse.value = true
  dialog.value = true
}

function addLesson() {
  form.course.lessons.push(newLesson())
}

function removeLesson(index: number) {
  form.course.lessons.splice(index, 1)
}

async function saveTpl() {
  if (!form.name.trim()) {
    ElMessage.warning('请填写模板名称')
    return
  }
  let course: any = null
  if (withCourse.value) {
    if (!form.course.audience.trim() || !form.course.final_goal.trim()) {
      ElMessage.warning('请填写适用对象和结课目标')
      return
    }
    for (let i = 0; i < form.course.lessons.length; i += 1) {
      const lesson = form.course.lessons[i]
      if (!lesson.title.trim() || !lesson.objective.trim() || !lesson.content.trim() ||
          !lesson.drillsText.trim() || !lesson.pass_standard.trim()) {
        ElMessage.warning(`请完整填写第 ${i + 1} 课`)
        return
      }
    }
    course = {
      audience: form.course.audience.trim(),
      final_goal: form.course.final_goal.trim(),
      lessons: form.course.lessons.map((lesson: any, index: number) => ({
        order: index + 1,
        title: lesson.title.trim(),
        objective: lesson.objective.trim(),
        content: lesson.content.trim(),
        drills: lesson.drillsText.split('\n').map((item: string) => item.trim()).filter(Boolean),
        pass_standard: lesson.pass_standard.trim(),
      })),
    }
  }
  saving.value = true
  try {
    if (editing.value) {
      await api.templates.update(editingId.value, {
        name: form.name.trim(),
        description: form.description || null,
        course_json: course,
      })
      ElMessage.success('课程模板已更新')
    } else {
      await api.templates.create({
        name: form.name.trim(), stroke: form.stroke, sex: form.sex,
        visibility: form.visibility, description: form.description || null, course_json: course,
      })
      ElMessage.success('课程模板已创建')
    }
    dialog.value = false
    await load()
  } catch {
    // 请求错误由统一拦截器展示。
  } finally {
    saving.value = false
  }
}

function openCourse(row: any) {
  selected.value = row
  courseVisible.value = true
}

async function downloadPdf(row: any) {
  if (!row?.id) return
  downloadingId.value = row.id
  try {
    const { data } = await api.templates.pdf(row.id)
    const url = URL.createObjectURL(data)
    const link = document.createElement('a')
    link.href = url
    link.download = `${row.name}.pdf`
    document.body.appendChild(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  } catch {
    // 错误提示由统一拦截器处理。
  } finally {
    downloadingId.value = ''
  }
}

function previewVideo(row: any) {
  if (!row?.video_url) return
  videoUrl.value = row.video_url
  videoTitle.value = `${row.name} · 示范视频`
  videoVisible.value = true
}

async function uploadVideo(row: any) {
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = 'video/mp4,video/quicktime,video/x-msvideo,video/x-matroska,video/webm'
  input.onchange = async () => {
    const file = input.files?.[0]
    if (!file) return
    const fd = new FormData()
    fd.append('file', file)
    try {
      ElMessage.info('正在上传并预计算地标，请稍候')
      await api.templates.attachVideo(row.id, fd)
      ElMessage.success(row.video_url ? '示范视频已替换' : '示范视频已上传')
      await load()
    } catch {}
  }
  input.click()
}

async function publish(row: any) {
  try {
    await ElMessageBox.confirm('发布后所有教练可见', '提示', { type: 'warning' })
  } catch {
    return
  }
  try {
    await api.templates.setVisibility(row.id, 'PUBLIC')
    await load()
  } catch {}
}

async function remove(row: any) {
  try {
    await ElMessageBox.confirm(`删除模板 ${row.name}？`, '提示', { type: 'warning' })
  } catch {
    return
  }
  try {
    await api.templates.remove(row.id)
    await load()
  } catch {}
}

const canPublish = computed(() => auth.isSystemAdmin || auth.isHeadCoach)
const canManage = (row: any) => canPublish.value || row.author_id === auth.user?.id
const totalLessons = (row: any) => row.course_json?.total_lessons || row.course_json?.lessons?.length || 0
const strokeText = (stroke?: string) => ({
  FREESTYLE: '自由泳', BREASTSTROKE: '蛙泳', BACKSTROKE: '仰泳', BUTTERFLY: '蝶泳', MIXED: '混合',
}[stroke || ''] || '-')

onMounted(load)
</script>

<style scoped>
.card-head, .lesson-head { display: flex; justify-content: space-between; align-items: center; }
.drawer-head { width: 100%; padding-right: 24px; }
.template-form { max-height: 68vh; overflow-y: auto; padding-right: 8px; }
.lesson-card { margin: 0 0 14px 90px; width: calc(100% - 90px); }
.add-lesson { margin-left: 90px; }
.course-description { color: #606266; line-height: 1.7; }
.course-tip { margin: 16px 0 24px; }
.el-timeline p { line-height: 1.7; }
.el-timeline li { margin: 4px 0; }
.pass-standard { padding: 10px; background: #f0f9eb; border-radius: 4px; color: #529b2e; }
.template-video { width: 100%; max-height: 70vh; background: #000; border-radius: 6px; }
.kf-layout { display: grid; grid-template-columns: minmax(0, 1.55fr) minmax(300px, 1fr); gap: 18px; }
@media (max-width: 1100px) { .kf-layout { grid-template-columns: 1fr; } }
.kf-stage { min-width: 0; }
.kf-video-wrap {
  position: relative; display: inline-block; width: 100%;
  background: #000; border-radius: 6px; overflow: hidden;
}
.kf-video-wrap video { display: block; width: 100%; max-height: 62vh; background: #000; }
.kf-canvas { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
.kf-toolbar { margin-top: 10px; display: flex; align-items: center; gap: 10px; }
.kf-phases { margin-top: 12px; display: flex; flex-wrap: wrap; gap: 8px; }
.kf-list { max-height: 72vh; overflow-y: auto; padding-right: 6px; }
.kf-group { margin-bottom: 14px; border-bottom: 1px dashed #e4edf7; padding-bottom: 10px; }
.kf-group-head { font-weight: 600; color: #1565c0; margin-bottom: 8px; }
.kf-item { display: flex; gap: 10px; padding: 6px 0; }
.kf-thumb { width: 132px; height: 78px; border-radius: 5px; background: #0b1520; flex: 0 0 auto; }
.kf-item-body { min-width: 0; flex: 1; }
.kf-notes { color: #5b6b7a; font-size: 12px; line-height: 1.5; margin: 4px 0; }
.kf-empty { padding: 4px 0 8px; }
.kf-sep { margin: 0 8px; color: #909399; }
.kf-unit { margin-left: 6px; }
</style>
