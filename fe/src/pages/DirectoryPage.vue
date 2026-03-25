<script setup>
import { computed, onMounted, onBeforeUnmount, ref } from 'vue'
import {
  fetchTags,
  fetchFiles,
  createTag,
  updateTag,
  deleteTag,
  createFile,
  updateFile,
  deleteFile,
} from '../lib/api'

import { getIconForFileInfo } from '../lib/fileIcon'

const tags = ref([])
const files = ref([])

const tagForm = ref({ name: '', icon: '' })
const fileForm = ref({ path: '', alias: '', tags: '' })

async function reload() {
  tags.value = await fetchTags()
  files.value = await fetchFiles()
}

function inferIsDirByPath(p) {
  if (!p) return false
  // 目录记录通常不会有扩展名；这里做一个“尽力而为”的推断
  const s = String(p)
  if (s.endsWith('/') || s.endsWith('\\')) return true
  const base = s.split(/[/\\]/).pop() || ''
  return !base.includes('.')
}

const filesWithIcon = computed(() =>
  (files.value || []).map((f) => {
    const isDir = f.is_dir != null ? Boolean(f.is_dir) : inferIsDirByPath(f.path)
    return {
      ...f,
      _icon: getIconForFileInfo({ path: f.path, tags: f.tags, is_dir: isDir }),
    }
  })
)

async function onCreateTag() {
  if (!tagForm.value.name) return
  await createTag({ name: tagForm.value.name, icon: tagForm.value.icon || null })
  tagForm.value = { name: '', icon: '' }
  await reload()
}

async function onCreateFile() {
  if (!fileForm.value.path || !fileForm.value.alias) return
  await createFile({ ...fileForm.value, tags: fileForm.value.tags || null })
  fileForm.value = { path: '', alias: '', tags: '' }
  await reload()
}

async function onDeleteTag(id) {
  await deleteTag(id)
  await reload()
}

async function onDeleteFile(id) {
  await deleteFile(id)
  await reload()
}

async function onQuickEditTag(t) {
  const name = prompt('name', t.name)
  if (name == null) return
  const icon = prompt('icon', t.icon || '')
  if (icon == null) return
  await updateTag(t.id, { name, icon: icon || null })
  await reload()
}

async function onQuickEditFile(f) {
  const path = prompt('path', f.path)
  if (path == null) return
  const alias = prompt('alias', f.alias)
  if (alias == null) return
  const tg = prompt('tags', f.tags || '')
  if (tg == null) return
  await updateFile(f.id, { path, alias, tags: tg || null })
  await reload()
}

function looksLikeImageUrl(u) {
  if (!u) return false
  const s = String(u).toLowerCase()
  return (
    s.startsWith('/api/local-file?') ||
    s.startsWith('http://') ||
    s.startsWith('https://') ||
    ['.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp', '.svg', '.tga', '.tif', '.tiff'].some((ext) => s.endsWith(ext))
  )
}

const tagsWithPreview = computed(() =>
  (tags.value || []).map((t) => ({
    ...t,
    _iconPreview: looksLikeImageUrl(t.icon) ? t.icon : null,
  }))
)

// ---- 右键菜单（对齐 Qt 的菜单习惯：右键弹自定义菜单） ----
const menu = ref({ show: false, x: 0, y: 0, type: null, item: null })

function hideMenu() {
  menu.value.show = false
  menu.value.type = null
  menu.value.item = null
}

function openTagMenu(ev, t) {
  ev?.preventDefault?.()
  menu.value = { show: true, x: ev.clientX, y: ev.clientY, type: 'tag', item: t }
}

function openFileMenu(ev, f) {
  ev?.preventDefault?.()
  menu.value = { show: true, x: ev.clientX, y: ev.clientY, type: 'file', item: f }
}

function copyText(text) {
  if (!text) return
  navigator.clipboard?.writeText(String(text)).catch(() => {})
}

function onDocClick() {
  if (menu.value.show) hideMenu()
}

function onKeydown(e) {
  if (e.key === 'Escape') hideMenu()
}

// 用 addEventListener 而不是模板全局绑定，确保点击空白/滚动/ESC 能关闭
window.addEventListener('click', onDocClick)
window.addEventListener('contextmenu', onDocClick)
window.addEventListener('keydown', onKeydown)

onBeforeUnmount(() => {
  window.removeEventListener('click', onDocClick)
  window.removeEventListener('contextmenu', onDocClick)
  window.removeEventListener('keydown', onKeydown)
})

onMounted(reload)
</script>

<template>
  <div class="grid grid-cols-12 gap-4">
    <div class="col-span-5 space-y-4">
      <div class="rounded-lg border bg-white overflow-hidden">
        <div class="border-b px-4 py-3 text-sm font-medium">标签管理</div>
        <div class="p-4 space-y-3">
          <div class="grid grid-cols-1 gap-2">
            <input v-model="tagForm.name" class="rounded-md border px-3 py-2 text-sm" placeholder="name" />
            <input v-model="tagForm.icon" class="rounded-md border px-3 py-2 text-sm" placeholder="icon（本地预览图标路径，可选）" />
            <button class="rounded-md bg-slate-900 px-3 py-2 text-sm text-white" @click="onCreateTag">新增标签</button>
          </div>

          <div class="max-h-[55vh] overflow-auto">
            <div
              v-for="t in tagsWithPreview"
              :key="t.id"
              class="flex items-center justify-between border-b py-2 gap-3"
              @contextmenu.prevent
              @contextmenu.stop
              @contextmenu="openTagMenu($event, t)"
            >
              <div class="flex items-center gap-3 min-w-0">
                <div class="h-8 w-8 flex-none overflow-hidden rounded bg-slate-100 ring-1 ring-slate-200">
                  <img v-if="t._iconPreview" :src="t._iconPreview" class="h-full w-full object-cover" @error="$event.target.style.display = 'none'" />
                </div>
                <div class="min-w-0">
                  <div class="text-sm font-medium">{{ t.name }}</div>
                  <div class="truncate text-xs text-slate-500">{{ t.icon }}</div>
                </div>
              </div>
              <div class="flex gap-2">
                <button class="rounded-md border px-2 py-1 text-xs" @click="onQuickEditTag(t)">编辑</button>
                <button class="rounded-md border px-2 py-1 text-xs" @click="onDeleteTag(t.id)">删除</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="col-span-7 space-y-4">
      <div class="rounded-lg border bg-white overflow-hidden">
        <div class="border-b px-4 py-3 text-sm font-medium">文件管理</div>
        <div class="p-4 space-y-3">
          <div class="grid grid-cols-1 gap-2">
            <input v-model="fileForm.path" class="rounded-md border px-3 py-2 text-sm" placeholder="path" />
            <input v-model="fileForm.alias" class="rounded-md border px-3 py-2 text-sm" placeholder="alias" />
            <input v-model="fileForm.tags" class="rounded-md border px-3 py-2 text-sm" placeholder="tags（逗号分隔，可选）" />
            <button class="rounded-md bg-slate-900 px-3 py-2 text-sm text-white" @click="onCreateFile">新增文件</button>
          </div>

          <div class="max-h-[55vh] overflow-auto">
            <div
              v-for="f in filesWithIcon"
              :key="f.id"
              class="flex items-start justify-between border-b py-2 gap-3"
              @contextmenu.prevent
              @contextmenu.stop
              @contextmenu="openFileMenu($event, f)"
            >
              <div class="h-9 w-9 flex-none overflow-hidden rounded bg-slate-100 ring-1 ring-slate-200">
                <img :src="f._icon" class="h-full w-full object-contain" @error="$event.target.style.display = 'none'" />
              </div>
              <div class="min-w-0 flex-1">
                <div class="text-sm font-medium">{{ f.alias }}</div>
                <div class="break-all text-xs text-slate-500">{{ f.path }}</div>
                <div class="text-xs text-slate-500">tags: {{ f.tags }}</div>
              </div>
              <div class="flex gap-2 pt-1">
                <button class="rounded-md border px-2 py-1 text-xs" @click="onQuickEditFile(f)">编辑</button>
                <button class="rounded-md border px-2 py-1 text-xs" @click="onDeleteFile(f.id)">删除</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>

  <!-- 自定义右键菜单（标签/文件） -->
  <div
    v-if="menu.show"
    class="fixed z-50 w-56 overflow-hidden rounded-md border bg-white shadow-lg"
    :style="{ left: menu.x + 'px', top: menu.y + 'px' }"
    @click.stop
    @contextmenu.prevent
  >
    <div class="border-b px-3 py-2 text-xs font-medium text-slate-500">操作</div>

    <!-- Tag menu -->
    <template v-if="menu.type === 'tag'">
      <button class="flex w-full items-center justify-between px-3 py-2 text-sm hover:bg-slate-50" @click="onQuickEditTag(menu.item); hideMenu()">
        编辑标签
        <span class="text-xs text-slate-400">E</span>
      </button>
      <button class="flex w-full items-center justify-between px-3 py-2 text-sm hover:bg-slate-50" @click="copyText(menu.item?.name); hideMenu()">
        复制标签名
        <span class="text-xs text-slate-400">Copy</span>
      </button>
      <button class="flex w-full items-center justify-between px-3 py-2 text-sm hover:bg-slate-50" @click="onDeleteTag(menu.item?.id); hideMenu()">
        删除标签
        <span class="text-xs text-slate-400">Del</span>
      </button>
    </template>

    <!-- File menu -->
    <template v-else-if="menu.type === 'file'">
      <button class="flex w-full items-center justify-between px-3 py-2 text-sm hover:bg-slate-50" @click="onQuickEditFile(menu.item); hideMenu()">
        编辑记录
        <span class="text-xs text-slate-400">E</span>
      </button>
      <button class="flex w-full items-center justify-between px-3 py-2 text-sm hover:bg-slate-50" @click="copyText(menu.item?.path); hideMenu()">
        复制路径
        <span class="text-xs text-slate-400">Copy</span>
      </button>
      <button class="flex w-full items-center justify-between px-3 py-2 text-sm hover:bg-slate-50" @click="copyText(menu.item?.alias); hideMenu()">
        复制别名
        <span class="text-xs text-slate-400">A</span>
      </button>
      <button class="flex w-full items-center justify-between px-3 py-2 text-sm hover:bg-slate-50" @click="onDeleteFile(menu.item?.id); hideMenu()">
        删除记录
        <span class="text-xs text-slate-400">Del</span>
      </button>
    </template>

    <div class="border-t px-3 py-2 text-xs text-slate-400">ESC / 点击空白关闭</div>
  </div>
</template>
