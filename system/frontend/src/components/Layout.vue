<template>
  <div class="layout">
    <div v-if="sidebarOpen" class="sidebar-mask" @click="sidebarOpen = false" />
    <aside class="sidebar" :class="{ open: sidebarOpen }">
      <div class="brand" @click="router.push('/monitor')">
        <div class="brand-mark">颐</div>
        <div>
          <div class="brand-name">颐安守护</div>
          <div class="brand-sub">FALL GUARD · AI</div>
        </div>
      </div>

      <div class="nav-label">工作台</div>
      <nav class="nav">
        <button
          v-for="item in nav"
          :key="item.path"
          class="nav-item"
          :class="{ active: route.path === item.path }"
          @click="go(item.path)"
        >
          <el-icon :size="18"><component :is="item.icon" /></el-icon>
          <span>{{ item.label }}</span>
          <span v-if="item.path === '/alarms' && store.pending > 0" class="nav-badge">{{ store.pending }}</span>
        </button>
      </nav>

      <div class="nav-label" style="margin-top: 22px">管理</div>
      <nav class="nav">
        <button class="nav-item" :class="{ active: route.path === '/settings' }" @click="go('/settings')">
          <el-icon :size="18"><Setting /></el-icon><span>系统设置</span>
        </button>
      </nav>

      <div class="sidebar-foot">
        <div class="system-state">
          <span class="pulse-dot" :class="store.wsStatus === 'online' ? 'ok' : 'off'" />
          <div>
            <strong>{{ store.wsStatus === 'online' ? '实时通道已连接' : '实时通道重连中' }}</strong>
            <small>YOLOv8 · 边缘推理</small>
          </div>
        </div>
        <div class="version">v1.0.0 · 毕业设计原型</div>
      </div>
    </aside>

    <div class="main">
      <header class="header">
        <button class="menu-btn" @click="sidebarOpen = true">
          <el-icon :size="20"><Menu /></el-icon>
        </button>
        <div class="header-title">
          <h1>{{ route.meta.title }}</h1>
          <p>{{ route.meta.subtitle }}</p>
        </div>
        <div class="header-right">
          <div class="clock">
            <strong>{{ clock }}</strong>
            <span>{{ dateText }}</span>
          </div>
          <div class="ws-chip" :class="store.wsStatus">
            <span class="dot" />
            {{ store.wsStatus === 'online' ? '实时在线' : '连接中' }}
          </div>
          <el-dropdown trigger="click">
            <div class="user">
              <div class="avatar">{{ store.user?.display_name?.slice(0, 1) || '护' }}</div>
              <div class="user-meta">
                <strong>{{ store.user?.display_name || '护理员' }}</strong>
                <span>{{ store.user?.role === 'admin' ? '管理员' : '护理员' }}</span>
              </div>
              <el-icon><ArrowDown /></el-icon>
            </div>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item disabled>{{ store.user?.username }}</el-dropdown-item>
                <el-dropdown-item divided @click="logout">退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </header>

      <main class="content">
        <router-view />
      </main>

      <nav class="mobile-tabs">
        <button
          v-for="item in mobileNav"
          :key="item.path"
          class="mobile-tab"
          :class="{ active: route.path === item.path }"
          @click="go(item.path)"
        >
          <el-icon :size="19"><component :is="item.icon" /></el-icon>
          <span>{{ item.short }}</span>
          <i v-if="item.path === '/alarms' && store.pending > 0" class="mobile-badge">{{ store.pending }}</i>
        </button>
      </nav>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElNotification } from 'element-plus'
import { store } from '../store'
import { levelText } from '../utils'

const route = useRoute()
const router = useRouter()
const sidebarOpen = ref(false)
const now = ref(new Date())
let timer = null
let reconnectTimer = null
let socket = null

const nav = [
  { path: '/monitor', label: '实时监控', icon: 'VideoCamera' },
  { path: '/alarms', label: '告警中心', icon: 'Bell' },
  { path: '/records', label: '历史记录', icon: 'Tickets' },
  { path: '/stats', label: '统计分析', icon: 'DataAnalysis' }
]

const mobileNav = [
  { path: '/monitor', short: '监控', icon: 'VideoCamera' },
  { path: '/alarms', short: '告警', icon: 'Bell' },
  { path: '/records', short: '记录', icon: 'Tickets' },
  { path: '/stats', short: '统计', icon: 'DataAnalysis' },
  { path: '/settings', short: '设置', icon: 'Setting' }
]

const clock = computed(() =>
  now.value.toLocaleTimeString('zh-CN', { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' })
)
const dateText = computed(() => {
  const day = now.value.toLocaleDateString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit' })
  const week = now.value.toLocaleDateString('zh-CN', { weekday: 'short' })
  return `${day} · ${week}`
})

function go(path) {
  sidebarOpen.value = false
  router.push(path)
}

function logout() {
  store.logout()
  socket?.close()
  router.replace('/login')
}

function notifyAlarm(alarm) {
  ElNotification({
    title: `${levelText(alarm.level)} · ${alarm.camera_name}`,
    message: `${alarm.zone} · 评分 ${Number(alarm.score).toFixed(2)}，请立即查看`,
    type: alarm.level === 1 ? 'error' : 'warning',
    duration: 6000,
    position: 'bottom-right',
    onClick: () => router.push('/alarms')
  })
}

function connectWs() {
  if (!store.token) return
  const protocol = location.protocol === 'https:' ? 'wss' : 'ws'
  socket = new WebSocket(`${protocol}://${location.host}/ws/alarms?token=${encodeURIComponent(store.token)}`)
  socket.onopen = () => { store.wsStatus = 'online' }
  socket.onmessage = (event) => {
    try {
      const message = JSON.parse(event.data)
      if (message.type === 'alarm') {
        store.lastAlarm = message.data
        store.pending += 1
        notifyAlarm(message.data)
      } else if (message.type === 'pending') {
        store.pending = message.data.length
      }
    } catch (error) {
      console.warn('invalid ws message', error)
    }
  }
  socket.onclose = () => {
    store.wsStatus = 'offline'
    reconnectTimer = setTimeout(connectWs, 3000)
  }
  socket.onerror = () => socket?.close()
}

onMounted(() => {
  timer = setInterval(() => { now.value = new Date() }, 1000)
  connectWs()
})

onUnmounted(() => {
  clearInterval(timer)
  clearTimeout(reconnectTimer)
  socket?.close()
})
</script>
