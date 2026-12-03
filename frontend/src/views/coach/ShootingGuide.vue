<template>
  <div>
    <el-card class="intro">
      <template #header>拍摄规范：让分析真正可用的前提</template>
      <p>视频质量直接决定骨架识别率。现有低质量视频的有效帧占比不足 12%，系统无法给出可靠结论。请按下图机位与要求拍摄，并优先拍摄<b>侧面 45°、全身入画、10–60 秒</b>的完整划水周期。</p>
      <el-row :gutter="16" class="specs">
        <el-col :span="8">
          <div class="spec">
            <h4>支持格式</h4>
            <p>视频：mp4 / mov / avi / mkv / webm</p>
            <p>照片：JPG / PNG / HEIC（仅作建档参考）</p>
          </div>
        </el-col>
        <el-col :span="8">
          <div class="spec">
            <h4>大小与画质</h4>
            <p>单个视频 ≤ 500MB，建议 1080p、30fps</p>
            <p>编码优先 H.264；时长 10–60 秒</p>
          </div>
        </el-col>
        <el-col :span="8">
          <div class="spec">
            <h4>iPhone 用户</h4>
            <p>设置 → 相机 → 格式 → 选择「兼容性最佳」</p>
            <p>默认 HEVC 可能导致无法解析，请改用 H.264</p>
          </div>
        </el-col>
      </el-row>
    </el-card>

    <el-row :gutter="16" class="guide-row">
      <el-col :span="12" v-for="stroke in strokes" :key="stroke.key">
        <el-card class="stroke-card">
          <template #header>
            <div class="stroke-head">
              <span>{{ stroke.name }}</span>
              <el-tag size="small" type="info">{{ stroke.en }}</el-tag>
            </div>
          </template>

          <template v-if="hasExamples(stroke.key)">
            <h4 class="section-title">示范视频</h4>
            <div class="examples">
              <template v-for="view in VIEWS" :key="view.key">
                <div v-if="viewHasExamples(stroke.key, view.key)" class="example-col">
                  <div class="example-view-title">{{ view.name }}</div>
                  <template v-for="kind in KINDS" :key="kind.key">
                    <div v-if="getExample(stroke.key, view.key, kind.key)" class="example-item">
                      <div class="example-tag" :class="kind.key">{{ kind.name }}</div>
                      <video :src="exampleUrl(stroke.key, view.key, kind.key)" controls preload="metadata" />
                      <div class="example-title">{{ exampleTitle(stroke.key, view.key, kind.key) }}</div>
                    </div>
                  </template>
                </div>
              </template>
            </div>
          </template>

          <svg class="stroke-illustration" viewBox="0 0 360 150" role="img"
               :aria-label="`${stroke.name}姿态示意图`" v-html="stroke.figure" />

          <div class="diagram">
            <svg viewBox="0 0 360 150" role="img" aria-label="机位示意图">
              <rect x="8" y="10" width="344" height="130" rx="10" fill="#eef6ff" stroke="#b3d8ff" />
              <line x1="55" y1="14" x2="55" y2="136" stroke="#90caf9" stroke-dasharray="6 4" />
              <line x1="305" y1="14" x2="305" y2="136" stroke="#90caf9" stroke-dasharray="6 4" />
              <text x="20" y="28" font-size="10" fill="#607d8b">泳道</text>
              <ellipse cx="180" cy="78" rx="26" ry="11" fill="#ffffff" stroke="#409eff" stroke-width="2" />
              <text x="158" y="103" font-size="10" fill="#409eff">学员</text>
              <rect x="150" y="42" width="60" height="70" fill="none" stroke="#67c23a" stroke-dasharray="5 3" />
              <text x="214" y="52" font-size="10" fill="#67c23a">取景范围</text>
              <circle cx="52" cy="128" r="8" fill="#ffb74d" stroke="#f57c00" />
              <path d="M60 124 L96 106" stroke="#f57c00" stroke-width="2" marker-end="url(#arrow)" />
              <defs>
                <marker id="arrow" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
                  <path d="M0,0 L6,3 L0,6 z" fill="#f57c00" />
                </marker>
              </defs>
              <text x="20" y="145" font-size="10" fill="#f57c00">侧面 45° 机位</text>
            </svg>
          </div>

          <h4 class="section-title">视频拍摄要求</h4>
          <ul class="tips">
            <li v-for="item in stroke.video" :key="item">{{ item }}</li>
          </ul>
          <h4 class="section-title">照片拍摄要求</h4>
          <ul class="tips">
            <li v-for="item in stroke.photo" :key="item">{{ item }}</li>
          </ul>
          <el-alert type="warning" :closable="false" show-icon :title="stroke.warning" />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api } from '../../api/client'

type GuideEntry = { url: string; title: string }

const VIEWS = [
  { key: 'above', name: '水上机位' },
  { key: 'below', name: '水下机位' },
]
const KINDS = [
  { key: 'correct', name: '正确示范' },
  { key: 'wrong', name: '错误示范' },
]
const examples = ref<Record<string, Record<string, Record<string, GuideEntry>>>>({})

function getExample(stroke: string, view: string, kind: string): GuideEntry | undefined {
  return examples.value[stroke]?.[view]?.[kind]
}

function exampleUrl(stroke: string, view: string, kind: string): string {
  return getExample(stroke, view, kind)?.url || ''
}

function exampleTitle(stroke: string, view: string, kind: string): string {
  return getExample(stroke, view, kind)?.title || ''
}

function hasExamples(stroke: string): boolean {
  const byView = examples.value[stroke]
  return !!byView && Object.values(byView).some(entries => !!entries && Object.keys(entries).length > 0)
}

function viewHasExamples(stroke: string, view: string): boolean {
  const entries = examples.value[stroke]?.[view]
  return !!entries && Object.keys(entries).length > 0
}

onMounted(async () => {
  try {
    const { data } = await api.settings.public()
    examples.value = data.guide_examples || {}
  } catch {
    // 未配置示例视频时，页面按原样展示文字规范。
  }
})

const water = `<rect x="0" y="0" width="360" height="150" fill="#eef6ff"/>
  <line x1="0" y1="96" x2="360" y2="96" stroke="#90caf9" stroke-dasharray="6 4"/>`

const figureOf = (body: string) => `${water}
  <rect x="10" y="10" width="340" height="130" rx="10" fill="none" stroke="#cfe3ff"/>${body}`

const commonVideo = [
  '全身入画：头顶到脚掌完整可见，不要裁掉手臂或腿',
  '侧面 45° 拍摄，镜头保持水平，不俯拍也不仰拍',
  '固定机位，避免手持晃动；人物占画面高度 50%–70%',
  '一次拍摄包含 3–5 个完整划水周期，时长 10–60 秒',
  '光线充足，避开水面反光和逆光；不要在深色背景下拍摄',
  '训练结束后立即拍摄，避免人多遮挡泳道',
]

const commonPhoto = [
  '正面全身站立照：用于建档与姿态对照',
  '侧面全身站立照：观察身体流线',
  '关键动作定格：抱水、推水、换气各一张',
  '光线均匀，背景干净，不使用美颜或滤镜',
]

const strokes = [
  {
    key: 'FREESTYLE',
    name: '自由泳',
    en: 'Freestyle',
    figure: figureOf(`
      <ellipse cx="170" cy="86" rx="62" ry="12" fill="#ffcc80" stroke="#ef6c00" stroke-width="2"/>
      <circle cx="243" cy="84" r="11" fill="#ffe0b2" stroke="#ef6c00" stroke-width="2"/>
      <path d="M232 80 L285 62" stroke="#ef6c00" stroke-width="7" stroke-linecap="round"/>
      <path d="M120 88 L80 106" stroke="#ef6c00" stroke-width="7" stroke-linecap="round"/>
      <path d="M112 96 L72 98 M114 101 L78 108" stroke="#ef6c00" stroke-width="5" stroke-linecap="round"/>
      <text x="228" y="36" font-size="11" fill="#1565c0">俯卧 · 一臂前伸，一臂后划</text>`),
    video: [
      ...commonVideo,
      '重点拍到高肘抱水与推水阶段，手臂不要被水花完全遮挡',
      '优先拍摄换气侧的另一侧，便于观察身体滚转',
    ],
    photo: [...commonPhoto, '增加一张手臂前伸入水定格'],
    warning: '常见问题：只拍上半身、镜头仰拍、水面反光遮挡手臂，都会导致拖肘等指标失真。',
  },
  {
    key: 'BREASTSTROKE',
    name: '蛙泳',
    en: 'Breaststroke',
    figure: figureOf(`
      <ellipse cx="175" cy="84" rx="58" ry="13" fill="#ffcc80" stroke="#ef6c00" stroke-width="2"/>
      <circle cx="243" cy="82" r="11" fill="#ffe0b2" stroke="#ef6c00" stroke-width="2"/>
      <path d="M230 78 L286 64" stroke="#ef6c00" stroke-width="7" stroke-linecap="round"/>
      <path d="M230 90 L286 104" stroke="#ef6c00" stroke-width="7" stroke-linecap="round"/>
      <path d="M124 88 L96 66 L70 76" stroke="#ef6c00" stroke-width="6" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M124 90 L96 112 L70 102" stroke="#ef6c00" stroke-width="6" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
      <text x="190" y="34" font-size="11" fill="#1565c0">俯卧 · 收腿翻脚 · 双臂对称外划</text>`),
    video: [
      ...commonVideo,
      '侧面拍摄，重点记录收腿、翻脚、蹬夹与滑行四个阶段',
      '至少包含一次完整的“划手—收腿—蹬腿—滑行”循环',
    ],
    photo: [...commonPhoto, '增加一张蹬腿结束滑行定格，观察身体是否成流线'],
    warning: '常见问题：镜头太近导致脚部出画，收腿和蹬夹无法评估。',
  },
  {
    key: 'BACKSTROKE',
    name: '仰泳',
    en: 'Backstroke',
    figure: figureOf(`
      <ellipse cx="170" cy="76" rx="62" ry="12" fill="#ffcc80" stroke="#ef6c00" stroke-width="2"/>
      <circle cx="243" cy="72" r="11" fill="#ffe0b2" stroke="#ef6c00" stroke-width="2"/>
      <circle cx="247" cy="68" r="1.6" fill="#5d4037"/>
      <path d="M232 70 L286 50" stroke="#ef6c00" stroke-width="7" stroke-linecap="round"/>
      <path d="M120 80 L82 100" stroke="#ef6c00" stroke-width="7" stroke-linecap="round"/>
      <path d="M112 88 L74 84 M114 93 L78 94" stroke="#ef6c00" stroke-width="5" stroke-linecap="round"/>
      <text x="206" y="28" font-size="11" fill="#1565c0">仰卧 · 面部朝上</text>`),
    video: [
      ...commonVideo,
      '侧面或侧前方 45°，确保肩、髋、脚都能看到',
      '记录连续划水与打腿，避免只拍头部和肩部',
    ],
    photo: [...commonPhoto, '增加一张仰卧漂浮定格，观察身体是否平直'],
    warning: '常见问题：正面俯拍会让人体关键点重叠，侧面机位识别更稳定。',
  },
  {
    key: 'BUTTERFLY',
    name: '蝶泳',
    en: 'Butterfly',
    figure: figureOf(`
      <ellipse cx="170" cy="84" rx="60" ry="13" fill="#ffcc80" stroke="#ef6c00" stroke-width="2"/>
      <circle cx="243" cy="80" r="11" fill="#ffe0b2" stroke="#ef6c00" stroke-width="2"/>
      <path d="M230 78 L288 66" stroke="#ef6c00" stroke-width="7" stroke-linecap="round"/>
      <path d="M230 88 L288 100" stroke="#ef6c00" stroke-width="7" stroke-linecap="round"/>
      <path d="M110 90 C88 70 66 74 56 92 C48 106 64 116 78 106" stroke="#ef6c00" stroke-width="6" fill="none" stroke-linecap="round"/>
      <text x="196" y="34" font-size="11" fill="#1565c0">俯卧 · 双臂同步 · 两次打腿</text>`),
    video: [
      ...commonVideo,
      '侧面拍摄，重点记录两次打腿与出水换气',
      '至少包含 2 个完整蝶泳周期，动作不要被水花遮挡',
    ],
    photo: [...commonPhoto, '增加一张双臂同时入水定格'],
    warning: '常见问题：水花过大遮挡躯干、只拍一个动作瞬间，节奏类指标无法计算。',
  },
]
</script>

<style scoped>
.intro p { margin: 0 0 12px; line-height: 1.8; color: #606266; }
.specs { margin-top: 8px; }
.spec { background: #f7fbff; border: 1px solid #e3f0ff; border-radius: 8px; padding: 12px 14px; height: 100%; }
.spec h4 { margin: 0 0 8px; color: #1565c0; }
.spec p { margin: 4px 0; color: #606266; font-size: 13px; line-height: 1.6; }
.guide-row { margin-top: 16px; }
.stroke-card { margin-bottom: 16px; }
.stroke-head { display: flex; justify-content: space-between; align-items: center; }
.stroke-illustration { width: 100%; height: 180px; border-radius: 8px; background: #f5f7fa; display: block; }
.diagram { margin: 12px 0; }
.diagram svg { width: 100%; height: auto; display: block; }
.examples { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 10px; margin-bottom: 8px; }
.example-view-title { font-size: 12px; color: #909399; margin-bottom: 6px; }
.example-item { position: relative; margin-bottom: 10px; }
.example-item video { width: 100%; border-radius: 8px; background: #000; display: block; }
.example-tag {
  position: absolute; top: 6px; left: 6px; z-index: 1;
  padding: 1px 8px; border-radius: 10px; font-size: 12px; color: #fff;
}
.example-tag.correct { background: rgba(103, 194, 58, .9); }
.example-tag.wrong { background: rgba(245, 108, 108, .9); }
.example-title { margin-top: 4px; font-size: 12px; color: #606266; }
.section-title { margin: 12px 0 6px; font-size: 14px; color: #303133; }
.tips { margin: 0 0 12px; padding-left: 20px; color: #606266; font-size: 13px; line-height: 1.8; }
</style>
