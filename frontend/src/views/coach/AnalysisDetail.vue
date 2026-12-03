<template>
  <div v-loading="loading" class="detail">
    <template v-if="run">
      <el-page-header @back="$router.back()"
                      :content="qualityOk ? `分析详情 · 评分 ${run.score}` : '分析详情 · 数据不足'" />

      <el-card class="replay-card">
        <template #header>
          <div class="card-head">
            <span>动作回放 · 关键点追踪</span>
            <div class="replay-tools">
              <span v-if="overlayFrameCount" class="muted">{{ overlayFrameCount }} 帧关键点</span>
              <el-switch v-model="showSkeleton" active-text="骨架叠加" @change="onSkeletonToggle" />
            </div>
          </div>
        </template>
        <el-alert v-if="replayHint" type="info" :closable="false" show-icon :title="replayHint" />
        <div v-if="videoUrl" class="replay-wrap">
          <div class="video-stage">
            <video ref="videoRef" :src="videoUrl" controls playsinline preload="metadata"
                   @loadedmetadata="onVideoMeta" @play="startLoop" @pause="onPause"
                   @seeked="drawFrame" @timeupdate="drawFrame" />
            <canvas ref="canvasRef" v-show="showSkeleton" class="skeleton-canvas" />
            <div v-show="showSkeleton && hudVisible" class="pose-hud">
              <div class="hud-title">关键点追踪</div>
              <div>左肘 {{ hud.leftElbow }}° · 右肘 {{ hud.rightElbow }}°</div>
              <div>躯干流线 {{ hud.torso }}°</div>
            </div>
          </div>
        </div>
      </el-card>

      <el-card v-if="keyframesLoading || keyframes.length" v-loading="keyframesLoading" class="keyframes-card">
        <template #header>
          <div class="card-head">
            <span>关键动作对比 · 标准参考 vs 学员</span>
            <div class="keyframe-tools">
              <el-select
                v-if="referenceOptions.length"
                v-model="referenceTemplateId"
                size="small"
                placeholder="选择标准模板"
                style="width: 250px"
                @change="onReferenceChange"
              >
                <el-option
                  v-for="t in referenceOptions"
                  :key="t.id"
                  :label="`${t.name}（${t.keyframe_count} 个技术点）`"
                  :value="t.id"
                />
                <el-option label="不对比标准（仅学员骨架）" value="" />
              </el-select>
              <span class="muted">点击图片放大查看</span>
            </div>
          </div>
        </template>
        <div class="keyframe-grid">
          <div v-for="(item, index) in keyframes" :key="item.url" class="keyframe-item">
            <div class="keyframe-head">
              <span class="keyframe-title">{{ item.title }}</span>
              <el-tag v-if="item.evaluation" size="small" :type="gradeType(item.evaluation.grade)">
                {{ item.evaluation.grade }}
              </el-tag>
            </div>
            <div v-if="item.reference" class="compare-pair">
              <div class="compare-col">
                <div class="compare-label">标准参考 · {{ item.reference.timestamp }}s</div>
                <el-image
                  :src="item.reference.url"
                  :preview-src-list="standardUrls"
                  fit="contain"
                  class="keyframe-image"
                  preview-teleported
                />
                <div v-if="item.reference.notes" class="compare-note">{{ item.reference.notes }}</div>
              </div>
              <div class="compare-col">
                <div class="compare-label">学员动作 · {{ item.time }}s</div>
                <el-image
                  :src="item.url"
                  :preview-src-list="keyframeUrls"
                  :initial-index="index"
                  fit="contain"
                  class="keyframe-image"
                  preview-teleported
                />
                <div class="keyframe-meta">
                  <span v-if="item.angles?.action_side" class="action-arm">
                    评价手臂 {{ item.angles.action_side === 'left' ? '左手' : '右手' }}
                    <template v-if="item.angles?.action_near === false">（远侧）</template>
                    <template v-else-if="item.angles?.action_near === true">（近侧）</template>
                    <template v-if="item.angles?.action_confidence != null">
                      · 置信度 {{ Math.round(item.angles.action_confidence * 100) }}%
                    </template>
                  </span>
                  <span v-if="item.angles?.left_elbow != null"> · 左肘 {{ item.angles.left_elbow }}°</span>
                  <span v-if="item.angles?.right_elbow != null"> · 右肘 {{ item.angles.right_elbow }}°</span>
                  <span v-if="item.angles?.torso != null"> · 躯干 {{ item.angles.torso }}°</span>
                </div>
              </div>
            </div>
            <template v-else>
              <el-image
                :src="item.url"
                :preview-src-list="keyframeUrls"
                :initial-index="index"
                fit="contain"
                class="keyframe-image"
                preview-teleported
              />
              <div class="keyframe-meta">
                {{ item.time }}s
                <span v-if="item.angles?.action_side" class="action-arm">
                  · 评价手臂 {{ item.angles.action_side === 'left' ? '左手' : '右手' }}
                  <template v-if="item.angles?.action_near === false">（远侧）</template>
                  <template v-else-if="item.angles?.action_near === true">（近侧）</template>
                  <template v-if="item.angles?.action_confidence != null">
                    · 置信度 {{ Math.round(item.angles.action_confidence * 100) }}%
                  </template>
                </span>
                <span v-if="item.angles?.left_elbow != null"> · 左肘 {{ item.angles.left_elbow }}°</span>
                <span v-if="item.angles?.right_elbow != null"> · 右肘 {{ item.angles.right_elbow }}°</span>
                <span v-if="item.angles?.torso != null"> · 躯干 {{ item.angles.torso }}°</span>
              </div>
            </template>
            <div v-if="item.evaluation" class="keyframe-eval">{{ item.evaluation.text }}</div>
            <div v-if="item.reference?.targets" class="keyframe-target">
              目标区间：{{ targetText(item.reference.targets) }}
            </div>
            <el-collapse v-if="item.wrong_reference" class="wrong-ref">
              <el-collapse-item title="查看常见错误示范" :name="index">
                <el-image
                  :src="item.wrong_reference.url"
                  :preview-src-list="[item.wrong_reference.url]"
                  fit="contain"
                  class="keyframe-image"
                  preview-teleported
                />
                <div v-if="item.wrong_reference.notes" class="compare-note">
                  {{ item.wrong_reference.notes }}
                </div>
              </el-collapse-item>
            </el-collapse>
          </div>
        </div>
      </el-card>

      <el-row :gutter="16" style="margin-top:16px">
        <el-col :span="16">
          <el-card>
            <template #header>
              <div class="card-head">
                <span>综合评分</span>
                <div>
                  <el-button type="primary" @click="openCompare">🎯 黄金对比</el-button>
                  <el-button type="success" :loading="generating" @click="doReport">📄 生成 PDF</el-button>
                </div>
              </div>
            </template>
            <template v-if="qualityOk">
              <el-progress :percentage="run.score || 0" :stroke-width="18"
                           :color="run.score >= 80 ? '#2e7d32' :
                                   run.score >= 60 ? '#f57c00' : '#d32f2f'" />
              <div class="summary">{{ run.summary }}</div>
            </template>
            <el-alert v-else type="warning" :closable="false" show-icon
                      title="数据不足，未生成评分和技术结论"
                      :description="`${run.summary} 量化阈值来自项目内的经验参考区间，不是官方标准。`" />
          </el-card>

          <el-card v-if="qualityOk" style="margin-top:16px">
            <template #header>📐 核心指标</template>
            <el-table :data="metricRows" size="small" border>
              <el-table-column prop="label" label="指标" width="140" />
              <el-table-column prop="value" label="实测值" width="110" />
              <el-table-column prop="target" label="标准区间" width="140" />
              <el-table-column label="结论" width="80">
                <template #default="{ row }">
                  <el-tag v-if="row.hasTarget" :type="row.ok ? 'success' : 'danger'" size="small">
                    {{ row.ok ? '✓ 达标' : '⚠ 偏离' }}
                  </el-tag>
                  <span v-else class="muted">无标准</span>
                </template>
              </el-table-column>
              <el-table-column prop="desc" label="说明" />
            </el-table>
            <p class="standard-note">标准区间为项目内经验参考值，非官方数据；不同泳姿与距离应分别解读。</p>
          </el-card>
        </el-col>

        <el-col :span="8">
          <el-card>
            <template #header>🔍 诊断结论</template>
            <div v-if="run.findings?.length">
              <el-collapse v-model="activeIdx" accordion>
                <el-collapse-item v-for="(f, i) in run.findings" :key="f.id" :title="f.title" :name="i">
                  <div class="finding">
                    <el-tag :type="sevTag(f.severity)" size="small">{{ f.severity }}优先</el-tag>
                    <p class="evidence">{{ f.evidence }}</p>
                    <p class="why"><b>为什么：</b>{{ f.why }}</p>
                    <p class="fix"><b>改法：</b>{{ f.fix }}</p>
                    <p v-if="f.drills?.length"><b>训练处方：</b></p>
                    <ul v-for="(d, j) in f.drills" :key="j" class="drills"><li>{{ d }}</li></ul>
                    <p v-if="f.cues?.length"><b>口诀：</b>{{ f.cues.join(' · ') }}</p>
                  </div>
                </el-collapse-item>
              </el-collapse>
            </div>
            <el-empty v-else description="恭喜！本次分析未发现明显问题" />
          </el-card>
        </el-col>
      </el-row>

      <el-card v-if="compareFrames.length" style="margin-top:16px">
        <template #header>🎯 黄金对比（绿=标准 / 红=学员 / 蓝=前后对比）</template>
        <el-image v-for="(src, i) in compareFrames" :key="i"
                  :src="src" fit="contain" style="width:48%; margin:1%"
                  :preview-src-list="compareFrames" :initial-index="i" />
      </el-card>
    </template>
  </div>

  <el-dialog v-model="compareDialog" title="选择对比方式" width="500px">
    <el-form label-width="90px">
      <el-form-item label="对比模式">
        <el-radio-group v-model="compareMode">
          <el-radio-button label="template">标准模板叠加</el-radio-button>
          <el-radio-button label="self">学员前后对比</el-radio-button>
        </el-radio-group>
      </el-form-item>
      <el-form-item v-if="compareMode === 'template'" label="标准模板">
        <el-select v-model="compareTemplateId" style="width:100%">
          <el-option v-for="t in templates" :key="t.id" :label="t.name + ' (' + t.sex + '·' + t.stroke + ')'"
                     :value="t.id" :disabled="!t.has_landmarks" />
        </el-select>
      </el-form-item>
      <el-form-item v-else label="基线 run">
        <el-select v-model="compareBaselineId" style="width:100%">
          <el-option v-for="r in otherRuns" :key="r.id"
                     :label="r.created_at.slice(0,19).replace('T',' ') + '  评分 ' + (r.score ?? '-')"
                     :value="r.id" />
        </el-select>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="compareDialog = false">取消</el-button>
      <el-button type="primary" :loading="comparing" @click="doCompare">开始对比</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { api } from '../../api/client'
import { computeAngle, drawPose, frameIndexAt } from '../../utils/pose'

const route = useRoute()
const loading = ref(true)
const run = ref<any>(null)
const templates = ref<any[]>([])
const runs = ref<any[]>([])
const compareFrames = ref<string[]>([])
const activeIdx = ref<number[]>([])

const compareDialog = ref(false)
const comparing = ref(false)
const compareMode = ref<'template' | 'self'>('template')
const compareTemplateId = ref('')
const compareBaselineId = ref('')
const generating = ref(false)

// ---- 动作回放：关键点骨架叠加 ----
const videoUrl = ref('')
const overlay = ref<any>(null)
const replayHint = ref('')
const showSkeleton = ref(true)
const videoRef = ref<HTMLVideoElement>()
const canvasRef = ref<HTMLCanvasElement>()
const hud = reactive({ leftElbow: '-', rightElbow: '-', torso: '-' })
const hudVisible = ref(false)
const overlayFrameCount = computed(() => overlay.value?.times?.length || 0)
const keyframes = ref<any[]>([])
const keyframesLoading = ref(false)
const keyframeUrls = computed(() => keyframes.value.map((item) => item.url))
const referenceOptions = ref<any[]>([])
const referenceTemplateId = ref('')
const standardUrls = computed(() =>
  keyframes.value.map((item) => item.reference?.url).filter((url: string | null) => !!url))
let rafId = 0
let lastHudIndex = -1

async function loadKeyframes(id: string) {
  keyframesLoading.value = true
  try {
    const { data } = await api.analysis.keyframes(id, referenceTemplateId.value || undefined)
    keyframes.value = data.items || []
  } catch {
    keyframes.value = []
  } finally {
    keyframesLoading.value = false
  }
}

function onReferenceChange() {
  if (run.value?.id) loadKeyframes(run.value.id)
}

function targetText(targets: any): string {
  const labels: Record<string, string> = { elbow: '肘角', torso: '躯干', head: '头部' }
  return Object.entries(targets || {})
    .filter(([, range]: any) => Array.isArray(range) && range.length === 2)
    .map(([key, range]: any) => `${labels[key] || key} ${Math.round(range[0])}–${Math.round(range[1])}°`)
    .join(' · ')
}

function gradeType(grade?: string): 'success' | 'primary' | 'warning' | 'info' {
  if (grade === '优秀') return 'success'
  if (grade === '良好') return 'primary'
  if (grade === '需改进') return 'warning'
  return 'info'
}

function onVideoMeta() {
  const video = videoRef.value
  const canvas = canvasRef.value
  if (!video || !canvas) return
  canvas.width = video.videoWidth || 1280
  canvas.height = video.videoHeight || 720
  drawFrame()
}

function clearCanvas() {
  const canvas = canvasRef.value
  if (canvas) canvas.getContext('2d')?.clearRect(0, 0, canvas.width, canvas.height)
  hudVisible.value = false
}

function updateHud(points: number[][], visibility: number[], canvas: HTMLCanvasElement, idx: number) {
  if (idx === lastHudIndex) return
  lastHudIndex = idx
  const w = canvas.width
  const h = canvas.height
  const left = computeAngle(points, visibility, 11, 13, 15, w, h)
  const right = computeAngle(points, visibility, 12, 14, 16, w, h)
  const torso = computeAngle(points, visibility, 11, 23, 27, w, h)
  hud.leftElbow = left == null ? '-' : String(Math.round(left))
  hud.rightElbow = right == null ? '-' : String(Math.round(right))
  hud.torso = torso == null ? '-' : String(Math.round(torso))
  hudVisible.value = left != null || right != null || torso != null
}

function drawFrame() {
  const canvas = canvasRef.value
  const video = videoRef.value
  const data = overlay.value
  if (!canvas || !video || !data || !showSkeleton.value) {
    clearCanvas()
    return
  }
  const idx = frameIndexAt(data.times || [], video.currentTime)
  if (idx < 0) return
  drawPose(data.points[idx], data.visibility[idx], canvas)
  updateHud(data.points[idx], data.visibility[idx], canvas, idx)
}

function startLoop() {
  if (rafId) return
  const tick = () => {
    drawFrame()
    rafId = requestAnimationFrame(tick)
  }
  rafId = requestAnimationFrame(tick)
}

function stopLoop() {
  if (rafId) {
    cancelAnimationFrame(rafId)
    rafId = 0
  }
}

function onPause() {
  stopLoop()
  drawFrame()
}

function onSkeletonToggle() {
  lastHudIndex = -1
  if (showSkeleton.value) drawFrame()
  else clearCanvas()
}

onBeforeUnmount(stopLoop)

const METRIC_META: Record<string, [string, string, string]> = {
  stroke_rate_spm: ['划频', '次/分', '每分钟完整划水次数'],
  cycle_s: ['单臂周期', '秒', '同一只手两次入水的时间间隔'],
  elbow_angle_catch_mean: ['抱水肘角', '°', '抱水阶段肘关节平均角度，越小越高肘'],
  elbow_angle_pull_mean: ['拉水肘角', '°', '拉水推水阶段平均肘角'],
  elbow_lag_p90: ['拖肘指数', '倍臂长', '肘低于手-肩连线的程度，正值越大越拖肘'],
  midline_cross_max: ['过中线幅度', '倍肩宽', '手越过身体中线的最大值'],
  hip_angle_p50: ['身体流线角', '°', '肩-髋-踝夹角，180° 为完全流线'],
  kick_range_ratio: ['打腿幅度', '倍躯干长', '踝关节上下运动总幅度'],
  arm_asym_deg: ['左右不对称度', '°', '左右肘角差的平均值'],
  shoulder_roll_p90: ['肩线滚转角', '°', '躯干绕纵轴转动幅度'],
  valid_ratio: ['有效帧占比', '', '骨架识别成功率'],
}

const qualityOk = computed(() => run.value?.score != null)

const metricRows = computed(() => {
  if (!run.value?.metrics) return []
  const m = run.value.metrics
  const t = run.value.targets || {}
  const rows: any[] = []
  for (const key of Object.keys(m)) {
    if (!(key in METRIC_META)) continue
    const [label, unit, desc] = METRIC_META[key]
    const v = m[key]
    const tg = t[key]
    const hasTarget = Array.isArray(tg) && (tg[0] != null || tg[1] != null)
    let target = '—', ok = false
    if (hasTarget && typeof v === 'number') {
      const [lo, hi] = tg
      const lo_s = lo != null ? `≥${lo.toFixed(1)}` : ''
      const hi_s = hi != null ? `≤${hi.toFixed(1)}` : ''
      target = [lo_s, hi_s].filter(Boolean).join(' / ') || '—'
      ok = (lo == null || v >= lo) && (hi == null || v <= hi)
    }
    rows.push({
      label,
      value: typeof v === 'number' ? `${v.toFixed(2)}${unit}` : `${v ?? '-'}${unit}`,
      target, ok, hasTarget, desc,
    })
  }
  return rows
})

const otherRuns = computed(() => runs.value.filter(r => r.id !== run.value?.id && r.status === 'DONE'))

async function load() {
  loading.value = true
  try {
    const id = route.params.id as string
    const { data: r } = await api.analysis.run(id)
    run.value = r
    if (r.status === 'DONE' && r.has_landmarks) {
      try {
        const { data } = await api.analysis.overlay(id)
        overlay.value = data
        videoUrl.value = data.video_url || ''
        if (!videoUrl.value) replayHint.value = '原始视频文件不可用，暂时无法回放'
      } catch {
        replayHint.value = '关键点数据读取失败，暂时无法叠加骨架'
      }
    } else if (r.status === 'DONE') {
      replayHint.value = '该分析记录没有关键点数据，无法叠加骨架'
    } else {
      replayHint.value = '解析完成后可查看动作回放'
    }
    const [{ data: ts }, { data: rs }] = await Promise.all([
      api.templates.list(), api.analysis.runs(),
    ])
    templates.value = ts
    runs.value = rs

    if (r.status === 'DONE' && r.has_landmarks) {
      try {
        const { data: opts } = await api.templates.referenceOptions(r.stroke)
        referenceOptions.value = opts || []
        const preferred = opts?.find((item: any) => item.id === r.template_id) || opts?.[0]
        referenceTemplateId.value = preferred?.id || ''
      } catch {
        referenceOptions.value = []
        referenceTemplateId.value = ''
      }
      if (videoUrl.value) await loadKeyframes(id)
    }
  } finally { loading.value = false }
}

function openCompare() {
  compareMode.value = 'template'
  compareTemplateId.value = templates.value.find(t => t.has_landmarks && t.stroke === run.value?.stroke)?.id || ''
  compareBaselineId.value = otherRuns.value[0]?.id || ''
  compareFrames.value = []
  compareDialog.value = true
}

async function doCompare() {
  comparing.value = true
  try {
    const payload: any = { run_id: run.value.id }
    if (compareMode.value === 'template') payload.template_id = compareTemplateId.value
    else payload.baseline_run_id = compareBaselineId.value
    const { data } = await api.analysis.compare(payload)
    compareFrames.value = data.frames
    compareDialog.value = false
    ElMessage.success(`已生成 ${data.count} 组对比帧`)
  } finally { comparing.value = false }
}

async function doReport() {
  generating.value = true
  try {
    const { data } = await api.reports.generate(run.value.id,
      compareFrames.value.length ? undefined : (compareTemplateId.value || undefined))
    if (data.pdf_url) {
      const { data: blob } = await api.reports.download(run.value.id)
      const url = URL.createObjectURL(new Blob([blob], { type: 'application/pdf' }))
      const a = document.createElement('a')
      a.href = url
      a.download = `游泳分析报告-${run.value.id}.pdf`
      a.click()
      URL.revokeObjectURL(url)
    }
    ElMessage.success('报告已生成并下载')
  } finally { generating.value = false }
}

const sevTag = (s: string) => ({ '高': 'danger', '中': 'warning', '低': 'success' }[s] || 'info')

onMounted(load)
</script>

<style scoped>
.card-head { display: flex; justify-content: space-between; align-items: center; }
.replay-card { margin-top: 16px; }
.replay-tools { display: flex; align-items: center; gap: 12px; }
.replay-wrap {
  display: flex; justify-content: center;
  background: #0b1220; border-radius: 8px; padding: 10px;
}
.video-stage { position: relative; display: inline-block; max-width: 100%; line-height: 0; }
.video-stage video { max-width: 100%; max-height: 460px; border-radius: 6px; background: #000; }
.skeleton-canvas {
  position: absolute; top: 0; left: 0; width: 100%; height: 100%;
  pointer-events: none;
}
.pose-hud {
  position: absolute; top: 10px; left: 10px;
  color: #fff8e1; background: rgba(10, 18, 28, .68);
  border-left: 3px solid #FFD54F; border-radius: 4px;
  padding: 6px 10px; font-size: 12px; line-height: 1.7;
  letter-spacing: .3px; pointer-events: none;
}
.hud-title { color: #FFD54F; font-weight: 600; margin-bottom: 2px; }
.muted { color: #909399; font-size: 12px; }
.keyframes-card { margin-top: 16px; }
.keyframe-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
@media (max-width: 900px) { .keyframe-grid { grid-template-columns: 1fr; } }
.keyframe-item { background: #fafcff; border: 1px solid #e4edf7; border-radius: 8px; padding: 8px; }
.keyframe-image { width: 100%; height: 280px; border-radius: 6px; display: block; background: #0b1520; }
.keyframe-head { margin-top: 6px; display: flex; justify-content: space-between; align-items: center; }
.keyframe-title { font-weight: 600; color: #1565c0; font-size: 13px; }
.keyframe-meta { margin-top: 2px; color: #78909c; font-size: 12px; }
.keyframe-eval {
  margin-top: 6px; padding: 6px 8px; border-left: 3px solid #409eff;
  background: #f1f7ff; border-radius: 4px;
  color: #475569; font-size: 12px; line-height: 1.6;
}
.keyframe-tools { display: flex; align-items: center; gap: 10px; }
.action-arm { color: #e65100; font-weight: 600; }
.compare-pair { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
.compare-col { min-width: 0; }
.compare-pair .keyframe-image { height: 220px; }
.compare-label { color: #607d8b; font-size: 12px; margin-bottom: 4px; }
.compare-note {
  margin-top: 4px; color: #5b6b7a; font-size: 12px; line-height: 1.5;
  max-height: 54px; overflow: hidden;
}
.keyframe-target { margin-top: 6px; color: #0277bd; font-size: 12px; }
.wrong-ref { margin-top: 6px; }
.summary { margin-top: 12px; line-height: 1.7; color: #37474f; }
.finding p { margin: 6px 0; line-height: 1.6; }
.muted { color: #909399; font-size: 12px; }
.standard-note { margin: 10px 0 0; color: #909399; font-size: 12px; }
.evidence { background: #fff8e1; padding: 8px 10px; border-radius: 6px; color: #e65100; }
.drills { padding-left: 18px; margin: 4px 0; }
.drills li { margin: 2px 0; }
</style>
