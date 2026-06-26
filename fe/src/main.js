import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'

import App from './App.vue'
import './style.css'

import AssetsPage from './pages/AssetsPage.vue'
import DirectoryPage from './pages/DirectoryPage.vue'
import TtsPage from './pages/TtsPage.vue'
import VideoPreprocessPage from './pages/VideoPreprocessPage.vue'

const routes = [
  { path: '/', redirect: '/assets' },
  { path: '/assets', component: AssetsPage },
  { path: '/directory', component: DirectoryPage },
  { path: '/tts', component: TtsPage },
  { path: '/video-preprocess', component: VideoPreprocessPage },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

createApp(App).use(router).mount('#app')

