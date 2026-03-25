<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { fetchAssets } from '../lib/api'

const q = ref('')
const loading = ref(false)
const items = ref([])
const total = ref(0)
const selected = ref(null)

// ---- 图片/图标预览相关 ----
function isLikelyImagePath(p) {
  if (!p) return false
  const s = String(p).toLowerCase()
  return ['.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp', '.tga', '.tif', '.tiff', '.svg'].some((ext) => s.endsWith(ext))
}

const selectedImages = computed(() => {
  const raw = selected.value?.pics_local
  if (!raw) return []
  // backend 可能返回 list / string / null
  const arr = Array.isArray(raw) ? raw : typeof raw === 'string' ? raw.split(/[\n,;]/).map((x) => x.trim()) : []
  // 过滤空值 + 明显不是图片的
  return arr.filter(Boolean).filter(isLikelyImagePath)
})

// ---- 右键菜单 ----
const menu = ref({ show: false, x: 0, y: 0, item: null })

function hideMenu() {
  menu.value.show = false
  menu.value.item = null
}

function openMenu(ev, it) {
  ev.preventDefault()
  selected.value = it
  menu.value = { show: true, x: ev.clientX, y: ev.clientY, item: it }
}

function copyText(text) {
  if (!text) return
  navigator.clipboard?.writeText(String(text)).catch(() => {})
}

function openUrl(url) {
  if (!url) return
  window.open(url, '_blank', 'noopener,noreferrer')
}

function openLocalPath(p) {
  // 浏览器无法直接打开本地路径；这里提供“复制路径”+“通过后端打开文件流(图片等)”两种。
  // 若是图片且后端已转换为 /api/local-file?... 则新窗口打开可以直接预览
  if (!p) return
  if (String(p).startsWith('/api/local-file?')) {
    openUrl(p)
  } else {
    copyText(p)
  }
}

// 点击空白/滚动/ESC 关闭菜单
function onDocClick() {
  if (menu.value.show) hideMenu()
}
function onKeydown(e) {
  if (e.key === 'Escape') hideMenu()
}

document.addEventListener('click', onDocClick)
document.addEventListener('contextmenu', onDocClick)
document.addEventListener('keydown', onKeydown)
onBeforeUnmount(() => {
  document.removeEventListener('click', onDocClick)
  document.removeEventListener('contextmenu', onDocClick)
  document.removeEventListener('keydown', onKeydown)
})

async function runSearch() {
  loading.value = true
  try {
    const data = await fetchAssets({ q: q.value, limit: 200, offset: 0 })
    items.value = data.items || []
    total.value = data.total || 0
    selected.value = items.value[0] || null
  } finally {
    loading.value = false
  }
}

watch(q, (val, oldVal) => {
  if (val === '' && oldVal !== '') runSearch()
})
</script>

<template>
  <div class="space-y-4">
    <div class="flex items-center gap-2">
      <input
        v-model="q"
        class="w-full rounded-md border bg-white px-3 py-2 text-sm shadow-sm focus:outline-none focus:ring"
        placeholder="支持 | & ()，例如：(水|木头)&贴图"
        @keyup.enter="runSearch"
      />
      <button class="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800" @click="runSearch">
        搜索
      </button>
      <button class="rounded-md border bg-white px-4 py-2 text-sm hover:bg-slate-50" @click="q = ''; runSearch()">清空</button>
    </div>

    <div class="text-sm text-slate-500">结果：{{ total }}（展示前 {{ items.length }} 条）</div>

    <div class="grid grid-cols-12 gap-4">
      <div class="col-span-7 overflow-hidden rounded-lg border bg-white">
        <div class="border-b px-4 py-3 text-sm font-medium">列表（右键更多）</div>
        <div class="max-h-[70vh] overflow-auto">
          <div v-if="loading" class="p-4 text-sm text-slate-500">加载中...</div>

          <button
            v-for="it in items"
            :key="it.id"
            class="flex w-full items-center gap-3 border-b px-4 py-3 text-left hover:bg-slate-50"
            :class="selected && selected.id === it.id ? 'bg-slate-50' : ''"
            @click="selected = it"
            @contextmenu="openMenu($event, it)"
          >
            <div class="h-14 w-20 flex-none overflow-hidden rounded bg-slate-100">
              <img v-if="it.preview" :src="it.preview" class="h-full w-full object-cover" @error="$event.target.style.display = 'none'" />
            </div>
            <div class="min-w-0">
              <div class="truncate text-sm font-medium">{{ it.title || '无标题' }}</div>
              <div class="truncate text-xs text-slate-500">{{ it.file_path }}</div>
              <div class="mt-1 flex flex-wrap gap-1" v-if="it.file_type || it.file_extension">
                <span class="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">{{ it.file_type || 'type?' }}</span>
                <span class="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">{{ it.file_extension || '' }}</span>
              </div>
            </div>
          </button>
        </div>
      </div>

      <div class="col-span-5 overflow-hidden rounded-lg border bg-white">
        <div class="border-b px-4 py-3 text-sm font-medium">详情</div>
        <div class="p-4 space-y-3" v-if="selected">
          <div class="aspect-[16/9] w-full overflow-hidden rounded bg-slate-100">
            <img
              v-if="selected.preview"
              :src="selected.preview"
              class="h-full w-full object-contain"
              @error="$event.target.style.display = 'none'"
            />
          </div>

          <div class="space-y-1 text-sm">
            <div><span class="text-slate-500">Title：</span>{{ selected.title }}</div>
            <div class="break-all"><span class="text-slate-500">Path：</span>{{ selected.file_path }}</div>
            <div class="break-all">
              <span class="text-slate-500">Web：</span>
              <a v-if="selected.web_url" class="text-blue-600 hover:underline" :href="selected.web_url" target="_blank">{{ selected.web_url }}</a>
            </div>
            <div class="whitespace-pre-wrap"><span class="text-slate-500">Note：</span>{{ selected.note }}</div>
          </div>

          <!-- pics_local: 逻辑补全（兼容字符串/列表；过滤非图片；可点开大图） -->
          <div v-if="selectedImages.length" class="space-y-2">
            <div class="flex items-center justify-between">
              <div class="text-sm font-medium">图片（{{ selectedImages.length }}）</div>
              <button class="rounded border bg-white px-2 py-1 text-xs hover:bg-slate-50" @click="copyText(JSON.stringify(selected.pics_local ?? '', null, 0))">
                复制 pics_local
              </button>
            </div>
            <div class="grid grid-cols-2 gap-2">
              <button
                v-for="(p, idx) in selectedImages"
                :key="idx"
                class="group overflow-hidden rounded bg-slate-100 text-left"
                @click="openLocalPath(p)"
                :title="p"
              >
                <img :src="p" class="h-32 w-full object-cover transition group-hover:scale-[1.02]" @error="$event.target.style.display = 'none'" />
              </button>
            </div>
          </div>
        </div>
        <div v-else class="p-4 text-sm text-slate-500">请选择一条记录</div>
      </div>
    </div>

    <!-- 右键菜单 UI -->
    <div
      v-if="menu.show"
      class="fixed z-50 w-56 overflow-hidden rounded-md border bg-white shadow-lg"
      :style="{ left: menu.x + 'px', top: menu.y + 'px' }"
      @click.stop
      @contextmenu.prevent
    >
      <div class="border-b px-3 py-2 text-xs font-medium text-slate-500">操作</div>
      <button class="flex w-full items-center justify-between px-3 py-2 text-sm hover:bg-slate-50" @click="copyText(menu.item?.file_path); hideMenu()">
        复制路径
        <span class="text-xs text-slate-400">Ctrl+C</span>
      </button>
      <button class="flex w-full items-center justify-between px-3 py-2 text-sm hover:bg-slate-50" @click="copyText(menu.item?.web_url); hideMenu()">
        复制网页链接
        <span class="text-xs text-slate-400">URL</span>
      </button>
      <button class="flex w-full items-center justify-between px-3 py-2 text-sm hover:bg-slate-50" @click="openUrl(menu.item?.web_url); hideMenu()">
        打开网页
        <span class="text-xs text-slate-400">↗</span>
      </button>
      <button
        class="flex w-full items-center justify-between px-3 py-2 text-sm hover:bg-slate-50"
        @click="copyText(String(menu.item?.title || '')); hideMenu()"
      >
        复制标题
        <span class="text-xs text-slate-400">T</span>
      </button>
      <div class="border-t px-3 py-2 text-xs text-slate-400">ESC / 点击空白关闭</div>
    </div>
  </div>
</template>
