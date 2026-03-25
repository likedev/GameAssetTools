<script setup>
import { ref, computed, onMounted } from 'vue'
import {
  fetchTtsTasks,
  createTtsTask,
  deleteTtsTask,
  fetchTtsLines,
  updateTtsLineStatus,
  updateTtsLineAudio,
  fetchTtsTaskStats,
  updateTtsTask,
  updateTtsLineParams,
  updateTtsLineText,
  reloadTtsCsv,
} from '../lib/api'

const tasks = ref([])
const selectedTaskId = ref(null)
const lines = ref([])
const stats = ref({ total: 0, pending: 0, done: 0, approved: 0 })

const taskForm = ref({ name: '', csv_path: '', spk_prompt: '' })
const creating = ref(false)
const editingSpk = ref(false)
const newSpkPrompt = ref('')

// 编辑语音参数弹窗
const editingLine = ref(null)
const editForm = ref({ emotion: '', temperature: '' })
const editingText = ref(null)
const textForm = ref({ en_text: '', zh_text: '' })

// 重新导入中
const reloading = ref(false)

// 状态颜色映射
const STATUS_COLORS = {
  pending: 'bg-slate-100 text-slate-500',
  done: 'bg-green-100 text-green-700',
  approved: 'bg-blue-100 text-blue-700',
}
const STATUS_LABELS = {
  pending: '未生成',
  done: '已生成',
  approved: '满意',
}

// 当前选中的任务
const selectedTask = computed(() => tasks.value.find(t => t.id === selectedTaskId.value))

async function reloadTasks() {
  tasks.value = await fetchTtsTasks()
}

async function selectTask(task) {
  selectedTaskId.value = task.id
  await Promise.all([reloadLines(), reloadStats()])
}

async function reloadLines() {
  if (!selectedTaskId.value) { lines.value = []; return }
  lines.value = await fetchTtsLines(selectedTaskId.value)
}

async function reloadStats() {
  if (!selectedTaskId.value) { stats.value = { total: 0, pending: 0, done: 0, approved: 0 }; return }
  stats.value = await fetchTtsTaskStats(selectedTaskId.value)
}

async function onCreateTask() {
  if (!taskForm.value.name || !taskForm.value.csv_path) return
  creating.value = true
  try {
    await createTtsTask({
      name: taskForm.value.name,
      csv_path: taskForm.value.csv_path,
      spk_prompt: taskForm.value.spk_prompt || null,
    })
    taskForm.value = { name: '', csv_path: '', spk_prompt: '' }
    await reloadTasks()
  } finally {
    creating.value = false
  }
}

function onEditSpkPrompt() {
  if (selectedTask.value) {
    newSpkPrompt.value = selectedTask.value.spk_prompt || ''
    editingSpk.value = true
  }
}

async function onSaveSpkPrompt() {
  if (!selectedTaskId.value) return
  await updateTtsTask(selectedTaskId.value, { spk_prompt: newSpkPrompt.value || null })
  editingSpk.value = false
  await reloadTasks()
}

async function onDeleteTask(task) {
  if (!confirm(`删除任务「${task.name}」？\n数据库记录会删除，音频文件不受影响。`)) return
  await deleteTtsTask(task.id)
  if (selectedTaskId.value === task.id) {
    selectedTaskId.value = null
    lines.value = []
    stats.value = { total: 0, pending: 0, done: 0, approved: 0 }
  }
  await reloadTasks()
}

async function onApproveLine(line) {
  const updated = await updateTtsLineStatus(line.id, {
    en_status: 'approved',
    zh_status: 'approved',
  })
  const idx = lines.value.findIndex(l => l.id === line.id)
  if (idx !== -1) lines.value[idx] = updated
  await reloadStats()
}

async function onDeleteAudio(line, lang) {
  const statusField = `${lang}_status`
  const audioField = `${lang}_audio`
  if (!confirm(`删除「${lang}」音频并设为未生成？`)) return
  const patch = { [statusField]: 'pending', [audioField]: null }
  await updateTtsLineAudio(line.id, patch)
  const idx = lines.value.findIndex(l => l.id === line.id)
  if (idx !== -1) {
    lines.value[idx] = { ...lines.value[idx], [statusField]: 'pending', [audioField]: null,
      [`${audioField}_url`]: null }
  }
  await reloadStats()
}

// 编辑语音参数（情感、温度）
function onEditParams(line) {
  editingLine.value = line
  editForm.value = {
    emotion: line.emotion || '',
    temperature: line.temperature || ''
  }
}

async function onSaveParams() {
  if (!editingLine.value) return
  const updated = await updateTtsLineParams(editingLine.value.id, {
    emotion: editForm.value.emotion || null,
    temperature: editForm.value.temperature || null,
  })
  const idx = lines.value.findIndex(l => l.id === editingLine.value.id)
  if (idx !== -1) lines.value[idx] = updated
  editingLine.value = null
}

function onCancelParams() {
  editingLine.value = null
}

// 编辑文字内容
function onEditText(line) {
  editingText.value = line
  textForm.value = {
    en_text: line.en_text || '',
    zh_text: line.zh_text || ''
  }
}

async function onSaveText() {
  if (!editingText.value) return
  const updated = await updateTtsLineText(editingText.value.id, {
    en_text: textForm.value.en_text || null,
    zh_text: textForm.value.zh_text || null,
  })
  const idx = lines.value.findIndex(l => l.id === editingText.value.id)
  if (idx !== -1) lines.value[idx] = updated
  editingText.value = null
}

function onCancelText() {
  editingText.value = null
}

// 重新导入 CSV
async function onReloadCsv() {
  if (!selectedTaskId.value) return
  if (!confirm('重新从 CSV 导入数据？\n现有状态和音频不会被覆盖。')) return
  reloading.value = true
  try {
    await reloadTtsCsv(selectedTaskId.value)
    await reloadLines()
  } finally {
    reloading.value = false
  }
}

// 情感配置
const EMO_COLORS = {
  friendly: 'bg-green-100 text-green-700',
  confident: 'bg-blue-100 text-blue-700',
  excited: 'bg-yellow-100 text-yellow-700',
  shocked: 'bg-purple-100 text-purple-700',
  angry: 'bg-red-100 text-red-700',
  sad: 'bg-indigo-100 text-indigo-700',
  panicked: 'bg-orange-100 text-orange-700',
  scared: 'bg-pink-100 text-pink-700',
  threatening: 'bg-gray-700 text-white',
  nervous: 'bg-amber-100 text-amber-700',
}

function parseEmotion(emotionStr) {
  if (!emotionStr) return []
  return emotionStr.split('+').map(tag => ({
    tag: tag.trim().toLowerCase(),
    color: EMO_COLORS[tag.trim().toLowerCase()] || 'bg-slate-100 text-slate-600'
  }))
}

function statusClass(s) { return STATUS_COLORS[s] || 'bg-slate-100' }
function statusLabel(s) { return STATUS_LABELS[s] || s }

onMounted(reloadTasks)
</script>

<template>
  <div class="flex h-[calc(100vh-8rem)] gap-4">

    <!-- 左侧：任务列表 -->
    <div class="w-72 flex-shrink-0 space-y-4">
      <!-- 新建任务 -->
      <div class="rounded-lg border bg-white overflow-hidden">
        <div class="border-b px-4 py-3 text-sm font-medium">新建 TTS 任务</div>
        <div class="space-y-2 p-4">
          <input v-model="taskForm.name" class="w-full rounded-md border px-3 py-2 text-sm" placeholder="任务名（英文/无空格）" />
          <input v-model="taskForm.csv_path" class="w-full rounded-md border px-3 py-2 text-sm" placeholder="CSV 完整路径，如 F:/data/voice.csv" />
          <input v-model="taskForm.spk_prompt" class="w-full rounded-md border px-3 py-2 text-sm" placeholder="音色参考音频路径（选填），如 F:/audio/ref.wav" />
          <div class="text-xs text-slate-400">提示：音色参考音频建议使用 wav 格式，确保文件存在</div>
          <button
            class="w-full rounded-md bg-slate-900 px-3 py-2 text-sm text-white disabled:opacity-50"
            :disabled="creating || !taskForm.name || !taskForm.csv_path"
            @click="onCreateTask"
          >
            {{ creating ? '创建中…' : '创建任务' }}
          </button>
        </div>
      </div>

      <!-- 任务列表 -->
      <div class="rounded-lg border bg-white overflow-hidden">
        <div class="border-b px-4 py-3 text-sm font-medium">任务列表</div>
        <div class="divide-y max-h-[60vh] overflow-auto">
          <div
            v-for="t in tasks"
            :key="t.id"
            class="px-4 py-3 cursor-pointer hover:bg-slate-50 transition"
            :class="selectedTaskId === t.id ? 'bg-blue-50' : ''"
            @click="selectTask(t)"
          >
            <div class="flex items-center justify-between gap-2">
              <div class="truncate text-sm font-medium">{{ t.name }}</div>
              <button class="flex-none rounded border px-1.5 py-0.5 text-xs text-slate-400 hover:text-red-500 hover:border-red-300"
                @click.stop="onDeleteTask(t)">删除</button>
            </div>
            <div class="mt-1 flex gap-3 text-xs text-slate-400">
              <span>csv: <span class="text-slate-500">{{ t.csv_path.split(/[/\\]/).pop() }}</span></span>
            </div>
          </div>
          <div v-if="!tasks.length" class="px-4 py-8 text-center text-sm text-slate-400">
            暂无任务，请先创建
          </div>
        </div>
      </div>
    </div>

    <!-- 右侧：语音行列表 -->
    <div class="flex-1 min-w-0">
      <!-- 无选中任务 -->
      <div v-if="!selectedTask" class="flex h-full items-center justify-center rounded-lg border bg-white">
        <div class="text-center text-slate-400">
          <div class="text-4xl mb-2">🎙</div>
          <div>选择左侧任务查看语音数据</div>
        </div>
      </div>

      <!-- 选中任务详情 -->
      <div v-else class="flex h-full flex-col rounded-lg border bg-white overflow-hidden">
        <!-- 头部统计 -->
        <div class="border-b px-6 py-4">
          <div class="flex items-center justify-between">
            <div>
              <div class="text-base font-semibold">{{ selectedTask.name }}</div>
              <div class="mt-1 flex gap-4 text-xs text-slate-500">
                <span>CSV: <span class="text-slate-600">{{ selectedTask.csv_path }}</span></span>
                <span>目录: <span class="text-slate-600">{{ selectedTask.base_dir }}</span></span>
              </div>
              <!-- 音色参考 -->
              <div class="mt-2 flex items-center gap-2 text-xs">
                <span class="text-slate-400">音色:</span>
                <template v-if="editingSpk">
                  <input v-model="newSpkPrompt" class="flex-1 rounded-md border px-2 py-1 text-xs" placeholder="音色参考音频路径" />
                  <button @click="onSaveSpkPrompt" class="rounded bg-blue-500 px-2 py-1 text-xs text-white hover:bg-blue-600">保存</button>
                  <button @click="editingSpk = false" class="rounded border px-2 py-1 text-xs hover:bg-slate-50">取消</button>
                </template>
                <template v-else>
                  <span v-if="selectedTask.spk_prompt" class="text-slate-600 truncate max-w-[300px]">{{ selectedTask.spk_prompt }}</span>
                  <span v-else class="text-slate-400 italic">未设置</span>
                  <button @click="onEditSpkPrompt" class="rounded border px-2 py-0.5 text-xs text-slate-500 hover:bg-slate-50">修改</button>
                </template>
              </div>
            </div>
            <div class="flex gap-4 text-sm">
              <div class="text-center">
                <div class="text-2xl font-bold text-slate-400">{{ stats.total }}</div>
                <div class="text-xs text-slate-400">总计</div>
              </div>
              <div class="text-center">
                <div class="text-2xl font-bold text-slate-500">{{ stats.pending }}</div>
                <div class="text-xs text-slate-400">未生成</div>
              </div>
              <div class="text-center">
                <div class="text-2xl font-bold text-green-600">{{ stats.done }}</div>
                <div class="text-xs text-slate-400">已生成</div>
              </div>
              <div class="text-center">
                <div class="text-2xl font-bold text-blue-600">{{ stats.approved }}</div>
                <div class="text-xs text-slate-400">满意</div>
              </div>
              <button
                class="ml-4 rounded border border-slate-300 px-3 py-1 text-xs text-slate-600 hover:bg-slate-100 disabled:opacity-50"
                :disabled="reloading"
                @click="onReloadCsv"
              >
                {{ reloading ? '导入中…' : '重新导入 CSV' }}
              </button>
            </div>
          </div>
        </div>

        <!-- 表格 -->
        <div class="flex-1 overflow-auto">
          <table class="w-full text-sm">
            <thead class="sticky top-0 bg-slate-50 text-xs text-slate-500 uppercase">
              <tr>
                <th class="px-3 py-2 text-center w-12">#</th>
                <th class="px-3 py-2 text-left min-w-[200px]">英文 Text</th>
                <th class="px-3 py-2 text-left min-w-[200px]">中文 Text</th>
                <th class="px-3 py-2 text-left w-28">情感/温度</th>
                <th class="px-3 py-2 text-center w-40">英文音频</th>
                <th class="px-3 py-2 text-center w-40">中文音频</th>
                <th class="px-3 py-2 text-center w-24">操作</th>
              </tr>
            </thead>
            <tbody class="divide-y">
              <tr v-for="line in lines" :key="line.id" class="hover:bg-slate-50">
                <!-- 行号 -->
                <td class="px-3 py-2 text-center text-slate-400">{{ line.row_index }}</td>

                <!-- 英文文字 -->
                <td class="px-3 py-2">
                  <div class="text-xs text-slate-500 truncate max-w-[240px]" :title="line.en_text">{{ line.en_text }}</div>
                </td>

                <!-- 中文文字 -->
                <td class="px-3 py-2">
                  <div class="text-xs text-slate-500 truncate max-w-[240px]" :title="line.zh_text">{{ line.zh_text }}</div>
                </td>

                <!-- 情感/温度 -->
                <td class="px-3 py-2">
                  <div class="flex flex-wrap gap-1">
                    <template v-if="parseEmotion(line.emotion).length">
                      <span
                        v-for="emo in parseEmotion(line.emotion)"
                        :key="emo.tag"
                        :class="['inline-block rounded px-1.5 py-0.5 text-xs font-medium', emo.color]"
                      >{{ emo.tag }}</span>
                    </template>
                    <span v-else class="text-xs text-slate-400">-</span>
                    <span class="text-xs text-slate-400 ml-1">/ {{ line.temperature || '-' }}</span>
                  </div>
                </td>

                <!-- 英文音频 + 状态 -->
                <td class="px-3 py-2 text-center">
                  <div class="flex flex-col items-center gap-1">
                    <span :class="['inline-block rounded px-1.5 py-0.5 text-xs font-medium', statusClass(line.en_status)]">
                      {{ statusLabel(line.en_status) }}
                    </span>
                    <audio v-if="line.en_audio_url" :src="line.en_audio_url" controls class="h-7 w-32" />
                  </div>
                </td>

                <!-- 中文音频 + 状态 -->
                <td class="px-3 py-2 text-center">
                  <div class="flex flex-col items-center gap-1">
                    <span :class="['inline-block rounded px-1.5 py-0.5 text-xs font-medium', statusClass(line.zh_status)]">
                      {{ statusLabel(line.zh_status) }}
                    </span>
                    <audio v-if="line.zh_audio_url" :src="line.zh_audio_url" controls class="h-7 w-32" />
                  </div>
                </td>

                <!-- 操作 -->
                <td class="px-3 py-2 text-center">
                  <div class="flex flex-col items-center gap-1">
                    <button
                      v-if="line.en_status === 'done' || line.zh_status === 'done'"
                      class="w-16 rounded border border-blue-300 bg-blue-50 px-2 py-1 text-xs text-blue-600 hover:bg-blue-100"
                      @click="onApproveLine(line)"
                    >满意</button>
                    <button
                      class="w-16 rounded border border-slate-200 px-2 py-1 text-xs text-slate-600 hover:bg-slate-50"
                      @click="onEditParams(line)"
                    >编辑</button>
                    <button
                      v-if="line.en_status === 'done'"
                      class="w-16 rounded border border-red-200 px-2 py-1 text-xs text-red-500 hover:bg-red-50"
                      @click="onDeleteAudio(line, 'en')"
                    >删 EN</button>
                    <button
                      v-if="line.zh_status === 'done'"
                      class="w-16 rounded border border-red-200 px-2 py-1 text-xs text-red-500 hover:bg-red-50"
                      @click="onDeleteAudio(line, 'zh')"
                    >删 ZH</button>
                  </div>
                </td>
              </tr>
              <tr v-if="!lines.length">
                <td colspan="7" class="px-3 py-12 text-center text-slate-400">
                  暂无数据
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>

  <!-- 编辑语音参数弹窗 -->
  <Teleport to="body">
    <div v-if="editingLine" class="fixed inset-0 z-50 flex items-center justify-center bg-black/50" @click.self="onCancelParams">
      <div class="w-[480px] rounded-lg bg-white p-6 shadow-xl">
        <h3 class="mb-4 text-lg font-medium">编辑语音参数</h3>
        <div class="space-y-4">
          <div>
            <label class="mb-1 block text-sm text-slate-600">情感标签</label>
            <input
              v-model="editForm.emotion"
              class="w-full rounded-md border px-3 py-2 text-sm"
              placeholder="如 angry,0.8 或 angry,0.8+nervous,0.3"
            />
            <div class="mt-1 text-xs text-slate-400">
              多个情感用 + 连接，如 angry,0.8+nervous,0.3
            </div>
          </div>
          <div>
            <label class="mb-1 block text-sm text-slate-600">温度 (temperature)</label>
            <input
              v-model="editForm.temperature"
              class="w-full rounded-md border px-3 py-2 text-sm"
              placeholder="如 0.7，范围 0.1-1.0"
            />
          </div>
        </div>
        <div class="mt-6 flex justify-end gap-2">
          <button
            class="rounded-md border px-4 py-2 text-sm text-slate-600 hover:bg-slate-50"
            @click="onCancelParams"
          >取消</button>
          <button
            class="rounded-md bg-blue-500 px-4 py-2 text-sm text-white hover:bg-blue-600"
            @click="onSaveParams"
          >保存</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>
