<template>
  <el-dialog
    v-model="visible"
    :title="student ? `上传视频 · ${student.name}` : '独立上传视频'"
    width="560px"
    :close-on-click-modal="false"
    @closed="uploadRef?.clearFiles()"
  >
    <el-form ref="formRef" :model="form" :rules="rules" label-width="90px" :disabled="!!currentVideo">
      <el-form-item label="归属学员" prop="studentId">
        <el-select
          v-model="form.studentId"
          filterable
          placeholder="请选择学员"
          style="width: 100%"
          :loading="loadingStudents"
          @change="onStudentChange"
        >
          <el-option
            v-for="item in studentOptions"
            :key="item.id"
            :label="`${item.name}（${item.phone}）`"
            :value="item.id"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="视频标题" prop="title">
        <el-input v-model="form.title" maxlength="128" placeholder="例如：第 3 课蛙泳腿练习" />
      </el-form-item>
      <el-form-item label="泳姿" prop="stroke">
        <el-select v-model="form.stroke" style="width: 100%">
          <el-option label="自由泳" value="FREESTYLE" />
          <el-option label="蛙泳" value="BREASTSTROKE" />
          <el-option label="仰泳" value="BACKSTROKE" />
          <el-option label="蝶泳" value="BUTTERFLY" />
        </el-select>
      </el-form-item>
      <el-form-item label="性别" prop="sex">
        <el-radio-group v-model="form.sex">
          <el-radio-button value="male">男</el-radio-button>
          <el-radio-button value="female">女</el-radio-button>
        </el-radio-group>
      </el-form-item>
      <el-form-item label="视频文件" required>
        <el-upload
          ref="uploadRef"
          drag
          :auto-upload="false"
          :limit="1"
          accept=".mp4,.mov,.avi,.mkv,.webm"
          :on-change="onFile"
          :on-remove="() => { file = null }"
          style="width: 100%"
        >
          <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
          <div class="el-upload__text">拖拽或点击选择视频</div>
          <template #tip>
            <div class="el-upload__tip">
              支持 mp4 / mov / avi / mkv / webm，单文件 ≤500MB，上传后自动开始解析。<br />
              iPhone 请在「设置 → 相机 → 格式」选择「兼容性最佳」，使用 H.264 编码。
            </div>
          </template>
        </el-upload>
      </el-form-item>
    </el-form>

    <div v-if="run" class="run-status">
      <div class="status-line">
        <span>解析状态</span>
        <el-tag :type="statusTag(run.status)">{{ statusText(run.status) }}</el-tag>
        <strong v-if="run.score != null" class="score">{{ run.score }} 分</strong>
      </div>
      <el-alert
        v-if="run.status === 'FAILED'"
        type="error"
        title="解析失败，可直接重新解析，无需重复上传"
        :description="errorSummary"
        :closable="false"
        show-icon
      />
      <el-alert
        v-else-if="run.status === 'DONE'"
        type="success"
        title="解析完成，可在视频历史中查看问题与生成报告"
        :closable="false"
        show-icon
      />
      <el-alert
        v-else
        type="info"
        title="任务已提交，状态会自动刷新；也可以关闭弹窗稍后在视频历史查看"
        :closable="false"
        show-icon
      />
    </div>
    <el-alert
      v-else-if="currentVideo"
      type="warning"
      title="视频已上传，但自动解析尚未启动，请点击重新解析"
      :closable="false"
      show-icon
    />

    <template #footer>
      <el-button @click="visible = false">{{ currentVideo ? '关闭' : '取消' }}</el-button>
      <el-button
        v-if="currentVideo && (!run || run.status === 'FAILED')"
        type="primary"
        :loading="submitting"
        @click="retry"
      >重新解析</el-button>
      <el-button
        v-else-if="!currentVideo"
        type="primary"
        :loading="submitting"
        @click="submit"
      >上传并自动解析</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import { api } from '../api/client'

const visible = defineModel<boolean>({ default: false })
const props = withDefaults(defineProps<{ student?: any | null }>(), { student: null })
const emit = defineEmits<{
  uploaded: [video: any]
  finished: [run: any]
}>()

const formRef = ref<FormInstance>()
const uploadRef = ref<any>()
const studentOptions = ref<any[]>([])
const loadingStudents = ref(false)
const file = ref<File | null>(null)
const currentVideo = ref<any>(null)
const run = ref<any>(null)
const submitting = ref(false)
let pollVersion = 0

const form = reactive({
  studentId: '',
  title: '',
  stroke: 'FREESTYLE',
  sex: 'male',
})

const rules: FormRules = {
  studentId: [{ required: true, message: '请选择学员', trigger: 'change' }],
  title: [{ required: true, message: '请填写视频标题', trigger: 'blur' }],
  stroke: [{ required: true, message: '请选择泳姿', trigger: 'change' }],
  sex: [{ required: true, message: '请选择性别', trigger: 'change' }],
}

const errorSummary = computed(() => (run.value?.error || '未知错误').split('\n')[0])

function defaultSex(student: any) {
  return student?.gender === 'FEMALE' ? 'female' : 'male'
}

async function prepare() {
  pollVersion += 1
  currentVideo.value = null
  run.value = null
  file.value = null
  uploadRef.value?.clearFiles()
  Object.assign(form, {
    studentId: props.student?.id || '',
    title: '',
    stroke: 'FREESTYLE',
    sex: defaultSex(props.student),
  })
  formRef.value?.clearValidate()
  if (props.student) {
    studentOptions.value = [props.student]
    return
  }
  loadingStudents.value = true
  try {
    studentOptions.value = (await api.students.list()).data
  } finally {
    loadingStudents.value = false
  }
}

function onStudentChange(id: string) {
  const selected = studentOptions.value.find(item => item.id === id)
  form.sex = defaultSex(selected)
}

const MAX_UPLOAD_BYTES = 500 * 1024 * 1024

function onFile(uploadFile: any) {
  const raw = uploadFile.raw || null
  if (raw && raw.size > MAX_UPLOAD_BYTES) {
    ElMessage.warning('视频不能超过 500MB，请压缩或分段上传')
    file.value = null
    uploadRef.value?.clearFiles()
    return
  }
  file.value = raw
  form.title = uploadFile.name?.replace(/\.[^.]+$/, '') || ''
}

async function startAnalysis() {
  const { data } = await api.analysis.trigger({
    video_id: currentVideo.value.id,
    stroke: form.stroke,
    sex: form.sex,
    sample_fps: 15,
  })
  run.value = data
  ElMessage.success('已自动开始解析')
  void poll(data.id)
}

async function submit() {
  if (!file.value) {
    ElMessage.warning('请选择视频文件')
    return
  }
  if (file.value.size > MAX_UPLOAD_BYTES) {
    ElMessage.warning('视频不能超过 500MB，请压缩或分段上传')
    return
  }
  await formRef.value?.validate()
  submitting.value = true
  try {
    const fd = new FormData()
    fd.append('file', file.value)
    fd.append('student_id', form.studentId)
    fd.append('title', form.title.trim())
    fd.append('stroke', form.stroke)
    fd.append('sex', form.sex)
    currentVideo.value = (await api.uploadVideo(fd)).data
    emit('uploaded', currentVideo.value)
    await startAnalysis()
  } finally {
    submitting.value = false
  }
}

async function retry() {
  if (!currentVideo.value) return
  submitting.value = true
  try {
    await startAnalysis()
  } finally {
    submitting.value = false
  }
}

async function poll(runId: string) {
  const version = ++pollVersion
  for (let i = 0; i < 90; i += 1) {
    await new Promise(resolve => setTimeout(resolve, 2000))
    if (version !== pollVersion) return
    const { data } = await api.analysis.run(runId)
    if (version !== pollVersion) return
    run.value = data
    if (data.status === 'DONE' || data.status === 'FAILED') {
      emit('finished', data)
      if (data.status === 'DONE') ElMessage.success(`解析完成，评分 ${data.score ?? '-'} 分`)
      else ElMessage.error('解析失败，请查看失败原因')
      return
    }
  }
  ElMessage.info('解析仍在进行，可稍后在视频历史中查看')
}

const statusTag = (status: string) => ({
  PENDING: 'info', RUNNING: 'warning', DONE: 'success', FAILED: 'danger',
}[status] || 'info') as 'info' | 'warning' | 'success' | 'danger'
const statusText = (status: string) => ({
  PENDING: '待解析', RUNNING: '解析中', DONE: '已完成', FAILED: '失败',
}[status] || status)

watch(visible, value => {
  if (value) void prepare()
})
</script>

<style scoped>
.run-status { margin-top: 16px; }
.status-line { display: flex; align-items: center; gap: 10px; margin-bottom: 10px; }
.score { color: #2e7d32; }
</style>
