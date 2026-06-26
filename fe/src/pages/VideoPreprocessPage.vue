<script setup>
import { computed, ref, watch } from 'vue'
import {
  AlertTriangle,
  CheckCircle2,
  Clipboard,
  FolderOpen,
  ListVideo,
  Play,
  RotateCcw,
  SlidersHorizontal,
  Video,
} from 'lucide-vue-next'
import { openInExplorer, runVideoPreprocess } from '../lib/api'

const presets = [
  {
    key: 'fast',
    name: 'MetaHuman Fast',
    note: '15fps / 720p / CRF 30，优先让 MetaHuman 先跑起来',
    fps: 15,
    maxWidth: 1280,
    maxHeight: 720,
    crf: 30,
    keepAudio: false,
  },
  {
    key: 'balanced',
    name: 'Balanced',
    note: '30fps / 1080p / CRF 26，保留更多动作细节',
    fps: 30,
    maxWidth: 1920,
    maxHeight: 1080,
    crf: 26,
    keepAudio: false,
  },
  {
    key: 'tiny',
    name: 'Preview Tiny',
    note: '15fps / 480p / CRF 34，用于快速试流程',
    fps: 15,
    maxWidth: 854,
    maxHeight: 480,
    crf: 34,
    keepAudio: false,
  },
]

const form = ref({
  inputDir: '',
  outputDir: '',
  preset: 'fast',
  fps: 15,
  maxWidth: 1280,
  maxHeight: 720,
  crf: 30,
  recursive: false,
  keepAudio: false,
  dryRun: false,
  overwrite: false,
})

const running = ref(false)
const result = ref(null)
const error = ref('')

const selectedPreset = computed(() => presets.find((preset) => preset.key === form.value.preset) || presets[0])
const canRun = computed(() => Boolean(form.value.inputDir.trim()) && !running.value)
const canOpenOutputDir = computed(() => {
  const data = result.value
  return Boolean(data?.output_dir && (data.processed > 0 || data.skipped > 0 || data.failed > 0))
})

const summaryCards = computed(() => {
  const data = result.value
  return [
    { label: '发现视频', value: data?.total ?? 0 },
    { label: '已处理', value: data?.processed ?? 0 },
    { label: '计划处理', value: data?.planned ?? 0 },
    { label: '跳过/失败', value: `${data?.skipped ?? 0}/${data?.failed ?? 0}` },
  ]
})

watch(
  () => form.value.preset,
  () => applyPreset(),
)

function applyPreset() {
  const preset = selectedPreset.value
  form.value.fps = preset.fps
  form.value.maxWidth = preset.maxWidth
  form.value.maxHeight = preset.maxHeight
  form.value.crf = preset.crf
  form.value.keepAudio = preset.keepAudio
}

function resetForm() {
  form.value = {
    inputDir: '',
    outputDir: '',
    preset: 'fast',
    fps: 15,
    maxWidth: 1280,
    maxHeight: 720,
    crf: 30,
    recursive: false,
    keepAudio: false,
    dryRun: false,
    overwrite: false,
  }
  result.value = null
  error.value = ''
}

function toNumber(value, fallback) {
  const n = Number(value)
  return Number.isFinite(n) ? n : fallback
}

async function onRun() {
  error.value = ''
  result.value = null
  running.value = true
  try {
    result.value = await runVideoPreprocess({
      input_dir: form.value.inputDir,
      output_dir: form.value.outputDir || null,
      fps: toNumber(form.value.fps, 15),
      max_width: toNumber(form.value.maxWidth, 1280),
      max_height: toNumber(form.value.maxHeight, 720),
      crf: toNumber(form.value.crf, 30),
      recursive: form.value.recursive,
      keep_audio: form.value.keepAudio,
      dry_run: form.value.dryRun,
      overwrite: form.value.overwrite,
    })
  } catch (err) {
    error.value = err?.response?.data?.detail || err?.message || '处理失败'
  } finally {
    running.value = false
  }
}

async function onOpenOutput() {
  if (!result.value?.output_dir) return
  try {
    await openInExplorer(result.value.output_dir)
  } catch (err) {
    error.value = err?.response?.data?.detail || err?.message || '无法打开输出目录'
  }
}

function copyText(text) {
  if (!text) return
  navigator.clipboard?.writeText(String(text)).catch(() => {})
}

function statusMeta(status) {
  const map = {
    processed: {
      label: '已处理',
      cls: 'border-emerald-200 bg-emerald-50 text-emerald-700',
    },
    planned: {
      label: '计划中',
      cls: 'border-blue-200 bg-blue-50 text-blue-700',
    },
    skipped: {
      label: '已跳过',
      cls: 'border-amber-200 bg-amber-50 text-amber-700',
    },
    failed: {
      label: '失败',
      cls: 'border-red-200 bg-red-50 text-red-700',
    },
  }
  return map[status] || { label: status || '-', cls: 'border-slate-200 bg-slate-50 text-slate-600' }
}
</script>

<template>
  <div class="space-y-5">
    <div class="flex flex-wrap items-start justify-between gap-4">
      <div>
        <div class="flex items-center gap-2 text-sm font-medium text-slate-500">
          <Video class="h-4 w-4" />
          MetaHuman Performance 输入预处理
        </div>
        <h1 class="mt-2 text-2xl font-semibold tracking-normal text-slate-950">视频降帧与降画质</h1>
        <p class="mt-1 max-w-3xl text-sm text-slate-500">
          批量把素材压到更适合 UE5 MetaHuman 跑骨骼动画的尺寸和帧率。默认生成副本，不改原视频。
        </p>
      </div>
      <div class="flex gap-2">
        <button
          class="inline-flex items-center gap-2 rounded-md border bg-white px-3 py-2 text-sm text-slate-700 hover:bg-slate-50"
          @click="resetForm"
        >
          <RotateCcw class="h-4 w-4" />
          重置
        </button>
        <button
          class="inline-flex items-center gap-2 rounded-md bg-slate-950 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
          :disabled="!canRun"
          @click="onRun"
        >
          <Play class="h-4 w-4" />
          {{ running ? '处理中...' : form.dryRun ? '预演处理' : '开始处理' }}
        </button>
      </div>
    </div>

    <div class="grid gap-4 xl:grid-cols-[420px_minmax(0,1fr)]">
      <section class="space-y-4">
        <div class="overflow-hidden rounded-lg border bg-white">
          <div class="flex items-center gap-2 border-b px-4 py-3 text-sm font-medium">
            <FolderOpen class="h-4 w-4 text-slate-500" />
            目录
          </div>
          <div class="space-y-3 p-4">
            <label class="block">
              <span class="mb-1 block text-xs font-medium text-slate-500">输入目录</span>
              <input
                v-model="form.inputDir"
                class="w-full rounded-md border px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-slate-300"
                placeholder="例如 D:/captures/metahuman"
              />
            </label>
            <label class="block">
              <span class="mb-1 block text-xs font-medium text-slate-500">输出目录（留空自动创建）</span>
              <input
                v-model="form.outputDir"
                class="w-full rounded-md border px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-slate-300"
                placeholder="默认：输入目录/_metahuman_preprocessed"
              />
            </label>
            <div class="grid grid-cols-2 gap-2">
              <label class="flex items-center gap-2 rounded-md border px-3 py-2 text-sm">
                <input v-model="form.recursive" type="checkbox" class="h-4 w-4 rounded border-slate-300" />
                扫描子目录
              </label>
              <label class="flex items-center gap-2 rounded-md border px-3 py-2 text-sm">
                <input v-model="form.overwrite" type="checkbox" class="h-4 w-4 rounded border-slate-300" />
                覆盖旧输出
              </label>
            </div>
          </div>
        </div>

        <div class="overflow-hidden rounded-lg border bg-white">
          <div class="flex items-center gap-2 border-b px-4 py-3 text-sm font-medium">
            <SlidersHorizontal class="h-4 w-4 text-slate-500" />
            预设与参数
          </div>
          <div class="space-y-4 p-4">
            <div class="grid gap-2">
              <button
                v-for="preset in presets"
                :key="preset.key"
                type="button"
                class="rounded-md border px-3 py-3 text-left transition hover:bg-slate-50"
                :class="form.preset === preset.key ? 'border-slate-900 bg-slate-50 ring-1 ring-slate-900' : 'border-slate-200'"
                @click="form.preset = preset.key"
              >
                <div class="flex items-center justify-between gap-3">
                  <span class="text-sm font-medium text-slate-900">{{ preset.name }}</span>
                  <CheckCircle2 v-if="form.preset === preset.key" class="h-4 w-4 text-emerald-600" />
                </div>
                <div class="mt-1 text-xs text-slate-500">{{ preset.note }}</div>
              </button>
            </div>

            <div class="grid grid-cols-3 gap-2">
              <label class="block">
                <span class="mb-1 block text-xs font-medium text-slate-500">FPS</span>
                <input v-model.number="form.fps" type="number" min="1" max="120" class="w-full rounded-md border px-3 py-2 text-sm" />
              </label>
              <label class="block">
                <span class="mb-1 block text-xs font-medium text-slate-500">最大宽</span>
                <input v-model.number="form.maxWidth" type="number" min="16" class="w-full rounded-md border px-3 py-2 text-sm" />
              </label>
              <label class="block">
                <span class="mb-1 block text-xs font-medium text-slate-500">最大高</span>
                <input v-model.number="form.maxHeight" type="number" min="16" class="w-full rounded-md border px-3 py-2 text-sm" />
              </label>
            </div>

            <label class="block">
              <div class="mb-2 flex items-center justify-between text-xs font-medium text-slate-500">
                <span>CRF 质量（越大越小越糊）</span>
                <span class="rounded bg-slate-100 px-2 py-0.5 text-slate-700">{{ form.crf }}</span>
              </div>
              <input v-model.number="form.crf" type="range" min="18" max="40" class="w-full accent-slate-900" />
              <div class="mt-1 flex justify-between text-[11px] text-slate-400">
                <span>更清晰</span>
                <span>更轻量</span>
              </div>
            </label>

            <div class="grid grid-cols-2 gap-2">
              <label class="flex items-center gap-2 rounded-md border px-3 py-2 text-sm">
                <input v-model="form.keepAudio" type="checkbox" class="h-4 w-4 rounded border-slate-300" />
                保留音频
              </label>
              <label class="flex items-center gap-2 rounded-md border px-3 py-2 text-sm">
                <input v-model="form.dryRun" type="checkbox" class="h-4 w-4 rounded border-slate-300" />
                只预演
              </label>
            </div>
          </div>
        </div>
      </section>

      <section class="space-y-4">
        <div v-if="error" class="flex items-start gap-3 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          <AlertTriangle class="mt-0.5 h-4 w-4 flex-none" />
          <div>{{ error }}</div>
        </div>

        <div class="grid gap-3 sm:grid-cols-4">
          <div
            v-for="card in summaryCards"
            :key="card.label"
            class="rounded-lg border bg-white px-4 py-3"
          >
            <div class="text-xs font-medium text-slate-500">{{ card.label }}</div>
            <div class="mt-2 text-2xl font-semibold text-slate-950">{{ card.value }}</div>
          </div>
        </div>

        <div class="overflow-hidden rounded-lg border bg-white">
          <div class="flex flex-wrap items-center justify-between gap-3 border-b px-4 py-3">
            <div class="flex items-center gap-2 text-sm font-medium">
              <ListVideo class="h-4 w-4 text-slate-500" />
              处理结果
            </div>
            <div class="flex gap-2">
              <button
                class="inline-flex items-center gap-2 rounded-md border px-3 py-1.5 text-xs text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                :disabled="!result?.output_dir"
                @click="copyText(result?.output_dir)"
              >
                <Clipboard class="h-3.5 w-3.5" />
                复制输出目录
              </button>
              <button
                class="inline-flex items-center gap-2 rounded-md border px-3 py-1.5 text-xs text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                :disabled="!canOpenOutputDir"
                @click="onOpenOutput"
              >
                <FolderOpen class="h-3.5 w-3.5" />
                打开目录
              </button>
            </div>
          </div>

          <div v-if="running" class="flex min-h-[360px] items-center justify-center text-sm text-slate-500">
            正在调用 ffmpeg 处理，窗口保持打开即可。
          </div>

          <div v-else-if="!result" class="flex min-h-[360px] items-center justify-center px-6 text-center">
            <div>
              <div class="mx-auto flex h-12 w-12 items-center justify-center rounded-lg bg-slate-100">
                <Video class="h-6 w-6 text-slate-500" />
              </div>
              <div class="mt-3 text-sm font-medium text-slate-700">还没有处理结果</div>
              <div class="mt-1 text-xs text-slate-500">填好目录后点击开始处理；不确定参数时先用“只预演”。</div>
            </div>
          </div>

          <div v-else-if="!result.items?.length" class="flex min-h-[360px] items-center justify-center px-6 text-center text-sm text-slate-500">
            {{ result.message || '没有找到支持的视频文件。' }}
          </div>

          <div v-else class="max-h-[62vh] overflow-auto">
            <table class="w-full text-sm">
              <thead class="sticky top-0 bg-slate-50 text-xs text-slate-500">
                <tr>
                  <th class="w-28 px-3 py-2 text-left">状态</th>
                  <th class="px-3 py-2 text-left">源文件</th>
                  <th class="px-3 py-2 text-left">输出</th>
                  <th class="w-20 px-3 py-2 text-right">操作</th>
                </tr>
              </thead>
              <tbody class="divide-y">
                <tr v-for="item in result.items" :key="item.source + item.output" class="hover:bg-slate-50">
                  <td class="px-3 py-3 align-top">
                    <span :class="['inline-flex rounded-md border px-2 py-1 text-xs font-medium', statusMeta(item.status).cls]">
                      {{ statusMeta(item.status).label }}
                    </span>
                  </td>
                  <td class="px-3 py-3 align-top">
                    <div class="break-all text-xs text-slate-700">{{ item.source }}</div>
                    <div v-if="item.message" class="mt-1 line-clamp-2 text-xs text-slate-400">{{ item.message }}</div>
                  </td>
                  <td class="px-3 py-3 align-top">
                    <div class="break-all text-xs text-slate-700">{{ item.output }}</div>
                  </td>
                  <td class="px-3 py-3 text-right align-top">
                    <button class="rounded-md border px-2 py-1 text-xs hover:bg-white" @click="copyText(item.output)">复制</button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>
