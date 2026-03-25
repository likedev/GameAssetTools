<script setup>
import { computed } from 'vue'
import { useRoute, RouterLink, RouterView } from 'vue-router'

const route = useRoute()
const nav = [
  { to: '/assets', label: '搜索' },
  { to: '/directory', label: '目录' },
  { to: '/tts', label: 'TTS 语音' },
]

const active = computed(() => route.path)
</script>

<template>
  <div class="min-h-screen bg-slate-50 text-slate-900">
    <div class="flex min-h-screen">
      <aside class="w-60 border-r bg-white">
        <div class="px-4 py-4 font-semibold">Game Assets Tools</div>
        <nav class="px-2">
          <RouterLink
            v-for="item in nav"
            :key="item.to"
            :to="item.to"
            class="block rounded-md px-3 py-2 text-sm hover:bg-slate-100"
            :class="active === item.to ? 'bg-slate-100 font-medium' : ''"
          >
            {{ item.label }}
          </RouterLink>
        </nav>
      </aside>

      <main class="flex-1">
        <header class="border-b bg-white px-6 py-4">
          <div class="text-sm text-slate-500">后台管理</div>
        </header>
        <div class="p-6">
          <RouterView />
        </div>
      </main>
    </div>
  </div>
</template>
