<template>
  <el-card>
    <template #header>
      <div class="card-head">
        <span>学员会员（{{ list.length }}）</span>
        <el-button type="primary" :icon="Plus" @click="open()">新增学员</el-button>
      </div>
    </template>

    <div class="search-bar">
      <el-input
        v-model="keyword"
        clearable
        placeholder="搜索姓名、本人手机号或家长手机号"
        style="width: 320px"
        @keyup.enter="load"
        @clear="load"
      />
      <el-select v-model="statusFilter" clearable placeholder="学习状态" style="width: 130px" @change="load">
        <el-option label="学习中" value="LEARNING" />
        <el-option label="已结业" value="GRADUATED" />
      </el-select>
      <el-select v-model="venueFilter" clearable placeholder="全部场馆" style="width: 190px" @change="load">
        <el-option v-for="venue in venues" :key="venue.id" :label="venue.name" :value="venue.id" />
      </el-select>
      <el-button type="primary" @click="load">查询</el-button>
      <el-button @click="resetSearch">重置</el-button>
    </div>

    <el-table :data="list" v-loading="loading">
      <el-table-column prop="name" label="姓名" width="100" fixed="left" />
      <el-table-column v-if="auth.isHeadCoach" prop="coach_name" label="归属教练" width="110" />
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.status === 'GRADUATED' ? 'info' : 'success'" size="small">
            {{ row.status === 'GRADUATED' ? '已结业' : '学习中' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="场馆" width="140">
        <template #default="{ row }">{{ row.venue_name || '未设置' }}</template>
      </el-table-column>
      <el-table-column prop="gender" label="性别" width="70">
        <template #default="{ row }">{{ genderLabel(row.gender) }}</template>
      </el-table-column>
      <el-table-column label="年龄" width="80">
        <template #default="{ row }">{{ row.age == null ? '待补全' : `${row.age} 岁` }}</template>
      </el-table-column>
      <el-table-column prop="birth_date" label="出生日期" width="115">
        <template #default="{ row }">{{ row.birth_date || '待补全' }}</template>
      </el-table-column>
      <el-table-column prop="phone" label="本人手机号" width="130" />
      <el-table-column label="家长联系人" width="150">
        <template #default="{ row }">
          <span v-if="row.guardian_name">{{ row.guardian_name }}<span v-if="row.guardian_relation">（{{ row.guardian_relation }}）</span></span>
          <span v-else>-</span>
        </template>
      </el-table-column>
      <el-table-column prop="guardian_phone" label="家长电话" width="130">
        <template #default="{ row }">{{ row.guardian_phone || '-' }}</template>
      </el-table-column>
      <el-table-column label="身高 / 体重" width="120">
        <template #default="{ row }">{{ row.height ?? '-' }} cm / {{ row.weight ?? '-' }} kg</template>
      </el-table-column>
      <el-table-column label="建档时间" width="150">
        <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column prop="note" label="备注" min-width="140" show-overflow-tooltip />
      <el-table-column label="操作" width="420" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="openUpload(row)">上传视频</el-button>
          <el-button link type="primary" @click="openHistory(row)">视频历史</el-button>
          <el-button link type="primary" @click="open(row)">编辑</el-button>
          <template v-if="row.status === 'GRADUATED'">
            <el-button link type="success" :loading="certLoadingId === row.id"
                       @click="downloadCertificate(row)">下载奖状</el-button>
            <el-button link type="primary" @click="reopen(row)">复学</el-button>
          </template>
          <el-button v-else link type="warning" @click="openGraduate(row)">结课</el-button>
          <el-button link type="danger" @click="remove(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>
  </el-card>

  <el-dialog v-model="dialog" :title="form.id ? '编辑学员' : '新增学员'" width="680px" :close-on-click-modal="false">
    <el-form ref="formRef" :model="form" :rules="rules" label-width="105px">
      <el-row :gutter="16">
        <el-col :span="12">
          <el-form-item label="姓名" prop="name"><el-input v-model="form.name" maxlength="64" /></el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="性别" prop="gender">
            <el-select v-model="form.gender" clearable placeholder="请选择" style="width: 100%">
              <el-option label="男" value="MALE" />
              <el-option label="女" value="FEMALE" />
              <el-option label="其他" value="OTHER" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="出生日期" prop="birth_date">
            <el-date-picker
              v-model="form.birth_date"
              type="date"
              value-format="YYYY-MM-DD"
              placeholder="必填"
              :disabled-date="disabledDate"
              style="width: 100%"
            />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="年龄">
            <span>{{ formAge == null ? '选择出生日期后自动计算' : `${formAge} 岁` }}</span>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="本人手机号" prop="phone">
            <el-input v-model="form.phone" maxlength="11" placeholder="必填，11 位手机号" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="家长关系" prop="guardian_relation">
            <el-select v-model="form.guardian_relation" clearable placeholder="请选择" style="width: 100%">
              <el-option v-for="item in relations" :key="item" :label="item" :value="item" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="家长姓名" prop="guardian_name">
            <el-input v-model="form.guardian_name" placeholder="选填" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="家长电话" prop="guardian_phone">
            <el-input v-model="form.guardian_phone" maxlength="11" placeholder="选填" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="身高（cm）" prop="height">
            <el-input-number v-model="form.height" :min="1" :max="250" :precision="1" style="width: 100%" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="体重（kg）" prop="weight">
            <el-input-number v-model="form.weight" :min="1" :max="300" :precision="1" style="width: 100%" />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="所属场馆" prop="venue_id">
            <el-select v-model="form.venue_id" clearable filterable placeholder="默认使用我的默认场馆" style="width: 100%">
              <el-option v-for="venue in venues" :key="venue.id" :label="venue.name" :value="venue.id" />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="学习状态" prop="status">
            <el-radio-group v-model="form.status">
              <el-radio-button value="LEARNING">学习中</el-radio-button>
              <el-radio-button value="GRADUATED">已结业</el-radio-button>
            </el-radio-group>
          </el-form-item>
        </el-col>
      </el-row>
      <el-form-item label="备注" prop="note">
        <el-input v-model="form.note" type="textarea" :rows="3" maxlength="1000" show-word-limit />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialog = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="save">保存</el-button>
    </template>
  </el-dialog>

  <el-dialog v-model="graduateVisible" title="结课并生成奖状" width="640px" :close-on-click-modal="false">
    <el-form label-width="90px">
      <el-form-item label="学员">
        <span class="graduate-student">{{ graduateStudent?.name }}</span>
      </el-form-item>
      <el-form-item label="课程名称">
        <el-input v-model="graduateForm.course" maxlength="64" placeholder="例如：零基础蛙泳 10 课" />
      </el-form-item>
      <el-form-item label="结课日期">
        <el-date-picker v-model="graduateForm.date" type="date" value-format="YYYY-MM-DD" style="width: 100%" />
      </el-form-item>
      <el-form-item label="教练评语">
        <el-input
          v-model="graduateForm.comment"
          type="textarea"
          :rows="6"
          maxlength="600"
          show-word-limit
          placeholder="写一段给学员的结课评语，会打印在奖状上"
        />
      </el-form-item>
      <el-alert
        type="info"
        :closable="false"
        show-icon
        title="确认后学员将标记为「已结业」，并生成可打印的横版奖状 PDF；之后可随时重新下载。"
      />
    </el-form>
    <template #footer>
      <el-button @click="graduateVisible = false">取消</el-button>
      <el-button type="primary" :loading="graduating" @click="submitGraduate">确认结课并下载奖状</el-button>
    </template>
  </el-dialog>

  <VideoUploadDialog v-model="uploadVisible" :student="selectedStudent" />
  <StudentVideosDrawer v-model="historyVisible" :student="selectedStudent" />
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox, type FormInstance, type FormRules } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { api } from '../../api/client'
import { useAuthStore } from '../../stores/auth'
import VideoUploadDialog from '../../components/VideoUploadDialog.vue'
import StudentVideosDrawer from '../../components/StudentVideosDrawer.vue'

const auth = useAuthStore()
const list = ref<any[]>([])
const venues = ref<any[]>([])
const keyword = ref('')
const statusFilter = ref('')
const venueFilter = ref('')
const loading = ref(false)
const saving = ref(false)
const dialog = ref(false)
const uploadVisible = ref(false)
const historyVisible = ref(false)
const selectedStudent = ref<any>(null)
const graduateVisible = ref(false)
const graduateStudent = ref<any>(null)
const graduating = ref(false)
const certLoadingId = ref('')
const graduateForm = reactive({ course: '游泳课程', date: '', comment: '' })
const formRef = ref<FormInstance>()
const relations = ['父亲', '母亲', '祖父', '祖母', '外祖父', '外祖母', '其他']

const emptyForm = () => ({
  id: null,
  name: '',
  gender: '',
  birth_date: '',
  phone: '',
  guardian_name: '',
  guardian_relation: '',
  guardian_phone: '',
  height: null,
  weight: null,
  venue_id: '',
  status: 'LEARNING',
  note: '',
})
const form = reactive<any>(emptyForm())

function calculateAge(value?: string) {
  if (!value) return null
  const birth = new Date(`${value}T00:00:00`)
  if (Number.isNaN(birth.getTime())) return null
  const today = new Date()
  let age = today.getFullYear() - birth.getFullYear()
  if (today.getMonth() < birth.getMonth() ||
      (today.getMonth() === birth.getMonth() && today.getDate() < birth.getDate())) age -= 1
  return age
}
const formAge = computed(() => calculateAge(form.birth_date))
const rules = computed<FormRules>(() => ({
  name: [{ required: true, message: '请填写姓名', trigger: 'blur' }],
  birth_date: [{ required: true, message: '请选择出生日期', trigger: 'change' }],
  phone: [
    { required: true, message: '请填写本人手机号', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '请输入有效的 11 位大陆手机号', trigger: 'blur' },
  ],
  guardian_name: [],
  guardian_phone: [{
    validator: (_rule: any, value: string, callback: (error?: Error) => void) => {
      if (!value || /^1[3-9]\d{9}$/.test(value)) callback()
      else callback(new Error('请输入有效的 11 位大陆手机号'))
    },
    trigger: 'blur',
  }],
}))

async function loadVenues() {
  venues.value = (await api.venues.list()).data
}

async function load() {
  loading.value = true
  try {
    list.value = (await api.students.list({
      keyword: keyword.value.trim() || undefined,
      status: statusFilter.value || undefined,
      venueId: venueFilter.value || undefined,
    })).data
  } finally {
    loading.value = false
  }
}

function resetSearch() {
  keyword.value = ''
  statusFilter.value = ''
  venueFilter.value = ''
  void load()
}

function open(row?: any) {
  Object.assign(form, emptyForm(), row ? {
    id: row.id,
    name: row.name,
    gender: row.gender || '',
    birth_date: row.birth_date || '',
    phone: row.phone || '',
    guardian_name: row.guardian_name || '',
    guardian_relation: row.guardian_relation || '',
    guardian_phone: row.guardian_phone || '',
    height: row.height,
    weight: row.weight,
    venue_id: row.venue_id || '',
    status: row.status || 'LEARNING',
    note: row.note || '',
  } : {
    venue_id: auth.user?.default_venue_id || '',
  })
  dialog.value = true
  void nextTick(() => formRef.value?.clearValidate())
}

function openUpload(row: any) {
  selectedStudent.value = row
  uploadVisible.value = true
}

function openHistory(row: any) {
  selectedStudent.value = row
  historyVisible.value = true
}

async function save() {
  try {
    await formRef.value?.validate()
  } catch {
    return
  }
  const nullable = (value: any) => value === '' || value === undefined ? null : value
  const payload = {
    name: form.name.trim(),
    gender: nullable(form.gender),
    birth_date: form.birth_date,
    phone: form.phone.replace(/\s/g, ''),
    guardian_name: nullable(form.guardian_name?.trim()),
    guardian_relation: nullable(form.guardian_relation),
    guardian_phone: form.guardian_phone ? form.guardian_phone.replace(/\s/g, '') : null,
    height: form.height,
    weight: form.weight,
    venue_id: form.venue_id || null,
    status: form.status,
    note: nullable(form.note?.trim()),
  }
  saving.value = true
  try {
    if (form.id) await api.students.update(form.id, payload)
    else await api.students.create(payload)
    ElMessage.success('学员档案已保存')
    dialog.value = false
    await load()
  } catch {
    // 请求错误由统一拦截器展示。
  } finally {
    saving.value = false
  }
}

function todayStr() {
  const d = new Date()
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

async function openGraduate(row: any) {
  graduateStudent.value = row
  graduateForm.course = row.graduation_course || '游泳课程'
  graduateForm.date = todayStr()
  graduateForm.comment = row.graduation_comment || ''
  graduateVisible.value = true
  if (!graduateForm.comment) {
    try {
      const { data } = await api.analysis.runs(row.id)
      const done = (data || []).filter((item: any) => item.status === 'DONE' && item.summary)
      const latest = done.find((item: any) => item.score != null) || done[0]
      if (latest?.summary) graduateForm.comment = latest.summary
    } catch {
      // 没有分析记录时留空，由教练自行填写。
    }
  }
}

async function downloadCertificate(row: any) {
  certLoadingId.value = row.id
  try {
    const { data } = await api.students.certificate(row.id)
    const url = URL.createObjectURL(new Blob([data], { type: 'application/pdf' }))
    const link = document.createElement('a')
    link.href = url
    link.download = `${row.name}-结课证书.pdf`
    document.body.appendChild(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(url), 1500)
  } catch {
    // 错误提示由统一拦截器处理。
  } finally {
    certLoadingId.value = ''
  }
}

async function submitGraduate() {
  if (!graduateForm.comment.trim()) {
    ElMessage.warning('请填写结课评语')
    return
  }
  graduating.value = true
  try {
    await api.students.graduate(graduateStudent.value.id, {
      comment: graduateForm.comment.trim(),
      course: graduateForm.course.trim() || '游泳课程',
      graduated_at: graduateForm.date,
    })
    await downloadCertificate({
      id: graduateStudent.value.id,
      name: graduateStudent.value.name,
    })
    ElMessage.success('已结课并生成奖状')
    graduateVisible.value = false
    await load()
  } catch {
    // 错误提示由统一拦截器处理。
  } finally {
    graduating.value = false
  }
}

async function reopen(row: any) {
  try {
    await ElMessageBox.confirm(`确定将学员 ${row.name} 恢复为学习中？`, '提示', { type: 'warning' })
  } catch {
    return
  }
  try {
    await api.students.update(row.id, { status: 'LEARNING' })
    ElMessage.success('已恢复为学习中')
    await load()
  } catch {}
}

async function remove(row: any) {
  try {
    await ElMessageBox.confirm(`确定删除学员 ${row.name}？其视频和分析记录也会受影响。`, '提示', { type: 'warning' })
  } catch {
    return
  }
  try {
    await api.students.remove(row.id)
    ElMessage.success('已删除')
    await load()
  } catch {}
}

const genderLabel = (gender: string) => ({ MALE: '男', FEMALE: '女', OTHER: '其他' }[gender] || '-')
const formatTime = (value: string) => value ? value.replace('T', ' ').slice(0, 16) : '-'
const disabledDate = (value: Date) => value.getTime() > Date.now()

onMounted(async () => {
  await loadVenues()
  await load()
})
</script>

<style scoped>
.card-head { display: flex; justify-content: space-between; align-items: center; }
.search-bar { display: flex; gap: 8px; margin-bottom: 16px; flex-wrap: wrap; }
.graduate-student { font-weight: 600; color: #1565c0; }
</style>
