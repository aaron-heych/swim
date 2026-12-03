<template>
  <el-card class="schedule-print">
    <template #header>
      <div class="card-head">
        <span>{{ auth.isHeadCoach ? '团队课表' : '我的课表' }}</span>
        <div class="no-print">
          <el-button :icon="Shop" @click="openVenueDialog">场馆管理</el-button>
          <el-button :icon="Share" @click="openShareDialog">分享课表</el-button>
          <el-button :icon="Printer" @click="printSchedule">打印 / 导出</el-button>
          <el-button type="primary" :icon="Plus" @click="quickCreate">新增课程</el-button>
        </div>
      </div>
    </template>

    <div class="toolbar no-print">
      <el-select v-model="selectedVenueId" placeholder="选择场馆" style="width: 220px" @change="loadLessons">
        <el-option v-for="venue in venues" :key="venue.id" :label="`${venue.name}（${venue.kind === 'POOL' ? '游泳馆' : '健身房'}）`" :value="venue.id" />
      </el-select>
      <el-button link type="primary" :disabled="!selectedVenueId || selectedVenueId === auth.user?.default_venue_id"
                 @click="setDefaultVenue">设为默认场馆</el-button>
      <el-select v-if="auth.isHeadCoach" v-model="coachFilter" placeholder="全部教练" clearable
                 style="width: 180px" @change="loadLessons">
        <el-option v-for="coach in coaches" :key="coach.id" :label="coach.name" :value="coach.id" />
      </el-select>
      <span class="hint">点击空白格新增，点击课程直接编辑</span>
      <div class="week-nav">
        <el-button :icon="ArrowLeft" circle size="small" @click="changeWeek(-7)" />
        <span class="week-label">{{ weekLabel }}</span>
        <el-button :icon="ArrowRight" circle size="small" @click="changeWeek(7)" />
        <el-button size="small" @click="goToday">本周</el-button>
      </div>
    </div>

    <el-alert v-if="!venues.length" type="warning" :closable="false" show-icon
              title="还没有场馆，请先点击「场馆管理」新增健身房或游泳馆，再排课。" />

    <div v-else class="grid-wrap">
      <div class="grid" ref="gridRef">
        <div class="grid-head time-col">时间</div>
        <div v-for="day in weekDays" :key="day.key" class="grid-head" :class="{ today: day.isToday }">
          <div>{{ day.weekday }}</div>
          <small>{{ day.label }}</small>
        </div>

        <template v-for="hour in hours" :key="hour">
          <div class="time-col">{{ String(hour).padStart(2, '0') }}:00</div>
          <div v-for="day in weekDays" :key="`${day.key}-${hour}`" class="cell"
               :data-slot="`${day.key}-${hour}`"
               @click="openCreateAt($event, day.key, hour)">
            <div v-for="lesson in cellLessons(day.key, hour)" :key="lesson.id"
                 class="lesson" :class="statusClass(lesson.status)"
                 @click.stop="openEditAt($event, lesson)">
              <div class="lesson-title">{{ lesson.title }}</div>
              <div class="lesson-meta">
                <span v-if="lesson.student_name">{{ lesson.student_name }}</span>
                <span v-if="auth.isHeadCoach">{{ lesson.coach_name }}</span>
              </div>
              <div v-if="lesson.stroke" class="lesson-stroke">{{ strokeLabel(lesson.stroke) }}</div>
            </div>
          </div>
        </template>

        <div v-if="editor" ref="editorRef" class="inline-editor no-print"
             :style="{ left: editorPos.left + 'px', top: editorPos.top + 'px' }" @click.stop>
          <div class="ie-head">
            <span>{{ editor.mode === 'edit' ? '编辑课程' : '新增课程' }}</span>
            <span class="ie-slot">{{ editor.date.slice(5) }} {{ String(editor.hour).padStart(2, '0') }}:00</span>
          </div>
          <el-input v-model="editForm.title" size="small" maxlength="128" placeholder="课程标题，如：蛙泳第 3 课" />
          <el-select v-model="editForm.stroke" size="small" placeholder="选择泳姿" style="width: 100%">
            <el-option v-for="stroke in strokes" :key="stroke.value" :label="stroke.label" :value="stroke.value" />
          </el-select>
          <el-select v-model="editForm.student_id" size="small" clearable filterable
                     placeholder="学员（可不选）" style="width: 100%">
            <el-option v-for="student in students" :key="student.id" :label="student.name" :value="student.id" />
          </el-select>
          <el-select v-model="editForm.status" size="small" style="width: 100%">
            <el-option label="已排课" value="SCHEDULED" />
            <el-option label="已完成" value="DONE" />
            <el-option label="已取消" value="CANCELLED" />
          </el-select>
          <el-input v-model="editForm.note" size="small" placeholder="备注（选填）" />
          <div class="ie-actions">
            <el-button size="small" type="primary" :loading="saving" @click="saveInline">保存</el-button>
            <el-button size="small" @click="closeEditor">取消</el-button>
            <el-button v-if="editor.mode === 'edit'" size="small" type="danger" plain
                       @click="deleteInline">删除</el-button>
          </div>
        </div>
      </div>
    </div>
  </el-card>

  <!-- 场馆管理 -->
  <el-dialog v-model="venueDialog" title="场馆管理" width="640px">
    <el-form :inline="true" :model="venueForm">
      <el-form-item label="名称" required>
        <el-input v-model="venueForm.name" placeholder="例如：城市游泳馆 A 馆" style="width: 200px" />
      </el-form-item>
      <el-form-item label="类型">
        <el-select v-model="venueForm.kind" style="width: 110px">
          <el-option label="游泳馆" value="POOL" />
          <el-option label="健身房" value="GYM" />
        </el-select>
      </el-form-item>
      <el-form-item>
        <el-button type="primary" :loading="venueSaving" @click="createVenue">新增</el-button>
      </el-form-item>
    </el-form>
    <el-form label-width="70px">
      <el-form-item label="地址">
        <el-input v-model="venueForm.address" placeholder="选填" />
      </el-form-item>
    </el-form>
    <el-table :data="venues" size="small" max-height="320">
      <el-table-column prop="name" label="名称" min-width="150" />
      <el-table-column label="类型" width="90">
        <template #default="{ row }">{{ row.kind === 'POOL' ? '游泳馆' : '健身房' }}</template>
      </el-table-column>
      <el-table-column prop="address" label="地址" min-width="140" show-overflow-tooltip />
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'info'" size="small">{{ row.is_active ? '启用' : '停用' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column v-if="auth.isHeadCoach" label="操作" width="150">
        <template #default="{ row }">
          <el-button link type="primary" @click="toggleVenue(row)">{{ row.is_active ? '停用' : '启用' }}</el-button>
          <el-button link type="danger" @click="removeVenue(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>
  </el-dialog>

  <!-- 分享课表 -->
  <el-dialog v-model="shareDialog" title="分享课表（只读链接）" width="620px">
    <el-form :inline="true">
      <el-form-item label="范围">
        <el-select v-model="shareVenueId" style="width: 220px">
          <el-option label="全部场馆" value="" />
          <el-option v-for="venue in venues" :key="venue.id" :label="venue.name" :value="venue.id" />
        </el-select>
      </el-form-item>
      <el-form-item>
        <el-button type="primary" :loading="shareSaving" @click="createShare">生成链接</el-button>
      </el-form-item>
    </el-form>
    <el-alert type="info" :closable="false" show-icon
              title="链接无需登录即可查看，学员姓名显示为“张*”，不包含手机号等联系方式；撤销后立即失效。" />
    <el-table :data="shares" size="small" style="margin-top: 12px">
      <el-table-column label="范围" width="130">
        <template #default="{ row }">{{ row.venue_name || '全部场馆' }}</template>
      </el-table-column>
      <el-table-column label="创建时间" width="150">
        <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.revoked_at ? 'info' : 'success'" size="small">{{ row.revoked_at ? '已撤销' : '有效' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="150">
        <template #default="{ row }">
          <el-button v-if="!row.revoked_at" link type="primary" @click="copyShare(row)">复制链接</el-button>
          <el-button v-if="!row.revoked_at" link type="danger" @click="revokeShare(row)">撤销</el-button>
        </template>
      </el-table-column>
    </el-table>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ArrowLeft, ArrowRight, Plus, Printer, Share, Shop } from '@element-plus/icons-vue'
import { api } from '../../api/client'
import { useAuthStore } from '../../stores/auth'

const auth = useAuthStore()
const hours = Array.from({ length: 15 }, (_, i) => i + 7)   // 07:00 - 21:00
const strokes = [
  { value: 'FREESTYLE', label: '自由泳' },
  { value: 'BREASTSTROKE', label: '蛙泳' },
  { value: 'BACKSTROKE', label: '仰泳' },
  { value: 'BUTTERFLY', label: '蝶泳' },
  { value: 'MIXED', label: '混合' },
]
const venues = ref<any[]>([])
const coaches = ref<any[]>([])
const students = ref<any[]>([])
const lessons = ref<any[]>([])
const shares = ref<any[]>([])

const selectedVenueId = ref('')
const coachFilter = ref('')
const weekStart = ref(startOfWeek(new Date()))

const saving = ref(false)
const editor = ref<{ mode: 'create' | 'edit'; date: string; hour: number } | null>(null)
const editorPos = reactive({ left: 0, top: 0 })
const editorRef = ref<HTMLElement>()
const gridRef = ref<HTMLElement>()
const editForm = reactive<any>(emptyLesson())

const venueDialog = ref(false)
const venueSaving = ref(false)
const venueForm = reactive({ name: '', kind: 'POOL', address: '' })

const shareDialog = ref(false)
const shareSaving = ref(false)
const shareVenueId = ref('')

function pad(value: number) { return String(value).padStart(2, '0') }
function formatDate(date: Date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}
function startOfWeek(date: Date) {
  const result = new Date(date)
  const offset = (result.getDay() + 6) % 7
  result.setDate(result.getDate() - offset)
  result.setHours(0, 0, 0, 0)
  return result
}
function addDays(date: Date, days: number) {
  const result = new Date(date)
  result.setDate(result.getDate() + days)
  return result
}
function emptyLesson() {
  return { id: '', venue_id: '', student_id: '', title: '', stroke: '', date: formatDate(new Date()), hour: 9, status: 'SCHEDULED', note: '' }
}
const strokeLabel = (value: string) => strokes.find(item => item.value === value)?.label || value

const weekDays = computed(() => {
  const names = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
  const today = formatDate(new Date())
  return names.map((weekday, index) => {
    const date = addDays(weekStart.value, index)
    const key = formatDate(date)
    return { weekday, label: `${date.getMonth() + 1}/${date.getDate()}`, key, isToday: key === today }
  })
})
const weekLabel = computed(() => {
  const end = addDays(weekStart.value, 6)
  return `${formatDate(weekStart.value)} ~ ${formatDate(end)}`
})

function cellLessons(dateKey: string, hour: number) {
  return lessons.value.filter((item: any) =>
    item.start_at.slice(0, 10) === dateKey && Number(item.start_at.slice(11, 13)) === hour
  )
}

async function loadVenues() {
  venues.value = (await api.venues.list(auth.isHeadCoach)).data
  if (!venues.value.some(item => item.id === selectedVenueId.value)) {
    selectedVenueId.value = auth.user?.default_venue_id || venues.value[0]?.id || ''
  }
}

async function loadLessons() {
  if (!selectedVenueId.value) {
    lessons.value = []
    return
  }
  const { data } = await api.schedules.list({
    from: formatDate(weekStart.value),
    to: formatDate(addDays(weekStart.value, 7)),
    venue_id: selectedVenueId.value,
    coach_id: auth.isHeadCoach ? (coachFilter.value || undefined) : undefined,
  })
  lessons.value = data
}

async function loadStudents() {
  const targetCoach = auth.isHeadCoach ? (coachFilter.value || auth.user?.id) : undefined
  students.value = (await api.students.list(targetCoach ? { coachId: targetCoach } : {})).data
}

async function loadCoaches() {
  if (!auth.isHeadCoach) return
  coaches.value = (await api.users.list()).data
}

async function refreshAll() {
  await Promise.all([loadVenues(), loadStudents(), loadCoaches()])
  await loadLessons()
}

function changeWeek(days: number) {
  weekStart.value = addDays(weekStart.value, days)
  loadLessons()
}
function goToday() {
  weekStart.value = startOfWeek(new Date())
  loadLessons()
}

function positionEditor(cell: HTMLElement) {
  const grid = gridRef.value
  if (!grid) return
  const width = 268
  let left = cell.offsetLeft + cell.offsetWidth / 2 - width / 2
  left = Math.max(8, Math.min(left, Math.max(8, grid.clientWidth - width - 8)))
  let top = cell.offsetTop + 24
  if (top + 300 > grid.clientHeight) top = Math.max(8, cell.offsetTop - 276)
  editorPos.left = left
  editorPos.top = top
}

function openCreateAt(event: MouseEvent, dateKey: string, hour: number) {
  if (!selectedVenueId.value) { ElMessage.warning('请先选择场馆'); return }
  Object.assign(editForm, emptyLesson(), {
    venue_id: selectedVenueId.value,
    date: dateKey,
    hour,
  })
  positionEditor(event.currentTarget as HTMLElement)
  editor.value = { mode: 'create', date: dateKey, hour }
  loadStudents()
}

function openEditAt(event: MouseEvent, lesson: any) {
  Object.assign(editForm, {
    id: lesson.id,
    venue_id: lesson.venue_id,
    student_id: lesson.student_id || '',
    title: lesson.title,
    stroke: lesson.stroke || '',
    date: lesson.start_at.slice(0, 10),
    hour: Number(lesson.start_at.slice(11, 13)),
    status: lesson.status,
    note: lesson.note || '',
  })
  positionEditor(event.currentTarget as HTMLElement)
  editor.value = { mode: 'edit', date: editForm.date, hour: editForm.hour }
  loadStudents()
}

function closeEditor() {
  editor.value = null
}

function quickCreate() {
  if (!selectedVenueId.value) { ElMessage.warning('请先选择场馆'); return }
  const todayKey = formatDate(new Date())
  const dateKey = weekDays.value.some(day => day.key === todayKey) ? todayKey : weekDays.value[0].key
  const hour = hours.find(item => cellLessons(dateKey, item).length === 0) ?? 9
  const cell = gridRef.value?.querySelector(`[data-slot="${dateKey}-${hour}"]`) as HTMLElement | null
  if (!cell) { ElMessage.warning('请点击日历空白格新增课程'); return }
  Object.assign(editForm, emptyLesson(), { venue_id: selectedVenueId.value, date: dateKey, hour })
  positionEditor(cell)
  editor.value = { mode: 'create', date: dateKey, hour }
  loadStudents()
}

async function saveInline() {
  if (!editForm.title.trim()) { ElMessage.warning('请填写课程标题'); return }
  if (!editForm.stroke) { ElMessage.warning('请选择泳姿'); return }
  const payload = {
    venue_id: editForm.venue_id || selectedVenueId.value,
    student_id: editForm.student_id || null,
    coach_id: auth.isHeadCoach ? (coachFilter.value || auth.user?.id) : undefined,
    title: editForm.title.trim(),
    stroke: editForm.stroke,
    start_at: `${editForm.date}T${pad(editForm.hour)}:00:00`,
    status: editForm.status,
    note: editForm.note || null,
  }
  saving.value = true
  try {
    if (editForm.id) await api.schedules.update(editForm.id, payload)
    else await api.schedules.create(payload)
    ElMessage.success('课表已保存')
    closeEditor()
    await loadLessons()
  } catch {
    // 统一拦截器提示错误
  } finally {
    saving.value = false
  }
}

async function deleteInline() {
  try {
    await ElMessageBox.confirm('确定删除这节课？', '提示', { type: 'warning' })
  } catch { return }
  try {
    await api.schedules.remove(editForm.id)
    ElMessage.success('已删除')
    closeEditor()
    await loadLessons()
  } catch {}
}

async function setDefaultVenue() {
  await api.updateMe({ default_venue_id: selectedVenueId.value })
  await auth.fetchMe()
  ElMessage.success('已设为默认场馆')
}

function openVenueDialog() {
  venueDialog.value = true
}

async function createVenue() {
  if (!venueForm.name.trim()) { ElMessage.warning('请填写场馆名称'); return }
  venueSaving.value = true
  try {
    await api.venues.create({ ...venueForm, name: venueForm.name.trim() })
    ElMessage.success('场馆已新增')
    venueForm.name = ''
    venueForm.address = ''
    await loadVenues()
  } catch {
  } finally {
    venueSaving.value = false
  }
}

async function toggleVenue(row: any) {
  await api.venues.update(row.id, { is_active: !row.is_active })
  await loadVenues()
  await loadLessons()
}

async function removeVenue(row: any) {
  try {
    await ElMessageBox.confirm(`删除场馆 ${row.name}？已有排课的场馆无法删除。`, '提示', { type: 'warning' })
  } catch { return }
  try {
    await api.venues.remove(row.id)
    ElMessage.success('已删除')
    await loadVenues()
    await loadLessons()
  } catch {}
}

async function openShareDialog() {
  shareVenueId.value = selectedVenueId.value
  shareDialog.value = true
  shares.value = (await api.shares.list()).data
}

async function createShare() {
  shareSaving.value = true
  try {
    await api.shares.create({ venue_id: shareVenueId.value || null })
    shares.value = (await api.shares.list()).data
    ElMessage.success('链接已生成，可复制发给学员')
  } catch {
  } finally {
    shareSaving.value = false
  }
}

function shareLink(token: string) {
  return `${window.location.origin}/share/schedule/${token}`
}

async function copyShare(row: any) {
  try {
    await navigator.clipboard.writeText(shareLink(row.token))
    ElMessage.success('链接已复制')
  } catch {
    ElMessage.info(shareLink(row.token))
  }
}

async function revokeShare(row: any) {
  try {
    await ElMessageBox.confirm('撤销后该链接立即失效，确定撤销？', '提示', { type: 'warning' })
  } catch { return }
  await api.shares.remove(row.id)
  shares.value = (await api.shares.list()).data
  ElMessage.success('已撤销')
}

function printSchedule() {
  window.print()
}

const statusClass = (status: string) => ({
  SCHEDULED: 'is-scheduled', DONE: 'is-done', CANCELLED: 'is-cancelled',
}[status] || '')
const formatTime = (value: string) => value ? value.replace('T', ' ').slice(0, 16) : '-'

function handleDocumentMouseDown(event: MouseEvent) {
  if (!editor.value) return
  const target = event.target as HTMLElement
  if (editorRef.value?.contains(target)) return
  if (target.closest('.cell')) return
  if (target.closest('.el-popper, .el-overlay, .el-message-box')) return
  closeEditor()
}

onMounted(() => {
  refreshAll()
  document.addEventListener('mousedown', handleDocumentMouseDown)
})
onBeforeUnmount(() => document.removeEventListener('mousedown', handleDocumentMouseDown))
</script>

<style scoped>
.card-head { display: flex; justify-content: space-between; align-items: center; }
.toolbar { display: flex; align-items: center; gap: 12px; margin-bottom: 16px; flex-wrap: wrap; }
.week-nav { display: flex; align-items: center; gap: 6px; margin-left: auto; }
.week-label { font-weight: 600; min-width: 150px; text-align: center; }
.hint { color: #909399; font-size: 12px; }
.grid-wrap { overflow-x: auto; }
.grid { position: relative; display: grid; grid-template-columns: 64px repeat(7, minmax(110px, 1fr)); border-top: 1px solid #ebeef5; border-left: 1px solid #ebeef5; min-width: 860px; }
.grid-head { padding: 8px 6px; background: #f5f7fa; border-right: 1px solid #ebeef5; border-bottom: 1px solid #ebeef5; text-align: center; font-size: 13px; }
.grid-head.today { color: #409eff; font-weight: 600; }
.grid-head small { color: #909399; font-weight: 400; }
.time-col { padding: 8px 6px; background: #fafafa; border-right: 1px solid #ebeef5; border-bottom: 1px solid #ebeef5; font-size: 12px; color: #909399; text-align: center; }
.cell { min-height: 58px; border-right: 1px solid #ebeef5; border-bottom: 1px solid #ebeef5; padding: 2px; cursor: pointer; }
.cell:hover { background: #f0f7ff; }
.lesson { border-radius: 4px; padding: 3px 5px; font-size: 12px; margin-bottom: 3px; border-left: 3px solid #409eff; background: #ecf5ff; color: #303133; }
.lesson.is-done { border-left-color: #67c23a; background: #f0f9eb; }
.lesson.is-cancelled { border-left-color: #c0c4cc; background: #f4f4f5; color: #909399; text-decoration: line-through; }
.lesson-title { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.lesson-meta { display: flex; justify-content: space-between; gap: 4px; color: #606266; font-size: 11px; }
.lesson-stroke { color: #7a5af8; font-size: 11px; }
.inline-editor { position: absolute; z-index: 30; width: 268px; padding: 10px; background: #fff; border: 1px solid #dcdfe6; border-radius: 8px; box-shadow: 0 8px 24px rgba(0, 0, 0, 0.14); display: flex; flex-direction: column; gap: 6px; }
.ie-head { display: flex; justify-content: space-between; align-items: center; font-size: 13px; font-weight: 600; }
.ie-slot { color: #909399; font-weight: 400; font-size: 12px; }
.ie-actions { display: flex; gap: 8px; padding-top: 2px; }
</style>

<style>
@media print {
  .el-aside, .el-header, .no-print { display: none !important; }
  .el-main { padding: 0 !important; }
  .schedule-print { box-shadow: none !important; border: none !important; }
  .grid { min-width: 0 !important; }
}
</style>
