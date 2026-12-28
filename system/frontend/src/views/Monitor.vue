<template>
  <div>
    <div class="kpi-grid">
      <div class="kpi" style="--kpi-color:#e5484d;--kpi-soft:#fdeeee">
        <div class="kpi-icon"><el-icon :size="22"><Bell /></el-icon></div>
        <div class="kpi-body">
          <div class="label">今日告警</div>
          <div class="value">{{ summary.today_total ?? 0 }}<small>条</small></div>
          <div class="sub">待处理 {{ summary.pending ?? 0 }} 条</div>
        </div>
      </div>
      <div class="kpi" style="--kpi-color:#e79a16;--kpi-soft:#fff6e4">
        <div class="kpi-icon"><el-icon :size="22"><Timer /></el-icon></div>
        <div class="kpi-body">
          <div class="label">平均响应</div>
          <div class="value">{{ secondsText(summary.avg_response_seconds ?? null) }}</div>
          <div class="sub">从检测到护理员接单</div>
        </div>
      </div>
      <div class="kpi" style="--kpi-color:#2f6bff;--kpi-soft:#eaf0ff">
        <div class="kpi-icon"><el-icon :size="22"><VideoCamera /></el-icon></div>
        <div class="kpi-body">
          <div class="label">在线摄像头</div>
          <div class="value">{{ summary.running_cameras ?? 0 }}<small>/ {{ summary.cameras ?? 0 }} 路</small></div>
          <div class="sub">YOLOv8n · 8 FPS 抽帧</div>
        </div>
      </div>
      <div class="kpi" style="--kpi-color:#1f9d6b;--kpi-soft:#e9f8f1">
        <div class="kpi-icon"><el-icon :size="22"><CircleCheck /></el-icon></div>
        <div class="kpi-body">
          <div class="label">今日误报率</div>
          <div class="value">{{ (summary.false_rate ?? 0).toFixed(1) }}<small>%</small></div>
          <div class="sub">已闭环 {{ summary.closed_today ?? 0 }} 条</div>
        </div>
      </div>
    </div>

    <div class="monitor-grid">
      <aside class="card camera-pane">
        <div class="section-title">
          摄像头
          <span class="hint">{{ cameras.length }} 路</span>
        </div>
        <div class="camera-list">
          <div
            v-for="camera in cameras"
            :key="camera.id"
            class="camera-item"
            :class="{ active: camera.id === selectedId }"
            @click="selectCamera(camera.id)"
          >
            <div class="camera-top">
              <span class="dot" :class="{ on: camera.running }" />
              <strong>{{ camera.name }}</strong>
            </div>
            <div class="camera-loc">{{ camera.location }}</div>
            <div class="camera-meta">
              <span>{{ camera.running ? `${camera.fps.toFixed(1)} FPS` : '未运行' }}</span>
              <span>{{ camera.elders.length }} 位老人</span>
            </div>
            <div v-if="isAdmin" class="mini-actions" @click.stop>
              <button v-if="!camera.running" :disabled="busyId === camera.id" @click="startCamera(camera)">
                启动检测
              </button>
              <button v-else :disabled="busyId === camera.id" @click="stopCamera(camera)">
                停止
              </button>
              <button @click="selectCamera(camera.id)">查看</button>
            </div>
          </div>
        </div>
        <div v-if="selected?.source === 'demo'" class="about-box">
          <strong>演示提示</strong><br />
          当前 301 房间为内置合成场景，每 40 秒重演一次跌倒；同一摄像头 60 秒内去重，约 80 秒产生一条新告警，未处置达 5 条时暂停新增。
        </div>
      </aside>

      <section class="video-pane">
        <div class="video-shell">
          <img v-if="selected && selected.running" :key="streamKey" :src="stream" alt="实时监控画面" />
          <div v-else class="video-empty">
            <div>
              <el-icon :size="38"><VideoCamera /></el-icon>
              <strong>{{ selected ? '该摄像头尚未运行' : '请选择摄像头' }}</strong>
              <div>{{ selected ? '启动检测后即可查看实时画面' : '在左侧选择一个监控点位' }}</div>
              <el-button v-if="selected && isAdmin && !selected.running" type="primary" size="small" style="margin-top: 14px" @click="startCamera(selected)">
                启动检测
              </el-button>
            </div>
          </div>
          <div class="video-top">
            <span class="video-chip"><span class="live-dot" /> LIVE</span>
            <span class="video-chip" :class="{ demo: selected?.source === 'demo' }">{{ sourceLabel }}</span>
            <span class="video-chip">{{ selected?.name || '—' }}</span>
          </div>
          <div class="video-foot">
            <span>{{ selected?.location || '未选择点位' }}</span>
            <span>·</span>
            <span>AI 检测 {{ selected?.running ? '运行中' : '已停止' }}</span>
            <div class="right">
              <span class="mono">{{ clock }}</span>
              <span>{{ selected?.fps?.toFixed(1) || '0.0' }} FPS</span>
            </div>
          </div>
        </div>

        <div class="video-meta">
          <div>
            <h3>{{ selected?.name || '实时监控' }}</h3>
            <div class="sub">
              {{ selected?.location || '—' }} · 关联老人：{{ selected?.elders?.join('、') || '未绑定' }}
            </div>
          </div>
          <div class="actions">
            <el-button size="small" :disabled="!selected" @click="refreshStream">
              <el-icon><Refresh /></el-icon>刷新画面
            </el-button>
            <el-button size="small" type="primary" plain :disabled="!selected" @click="openSnapshot">
              <el-icon><Camera /></el-icon>抓拍留证
            </el-button>
          </div>
        </div>

        <div class="card" style="margin-top: 12px; padding: 14px 16px">
          <div class="section-title" style="margin-bottom: 8px">
            判定链路
            <span class="hint">单帧检测 → 轨迹特征 → 短时序状态机 → 分级告警</span>
          </div>
          <div class="pipeline-row">
            <div class="pipeline-step"><span>01</span><strong>YOLOv8n 检测</strong><small>人体框 / 置信度</small></div>
            <div class="pipeline-arrow">→</div>
            <div class="pipeline-step"><span>02</span><strong>IoU 跟踪</strong><small>轨迹 ID / 历史缓存</small></div>
            <div class="pipeline-arrow">→</div>
            <div class="pipeline-step"><span>03</span><strong>短时序判定</strong><small>速度 / 倾角 / 卧地时长</small></div>
            <div class="pipeline-arrow">→</div>
            <div class="pipeline-step"><span>04</span><strong>分级告警</strong><small>去重 / 推送 / 闭环</small></div>
          </div>
        </div>

        <div class="card" style="margin-top: 12px; padding: 14px 16px">
          <div class="section-title" style="margin-bottom: 6px">
            最近告警
            <span class="hint">点击进入告警中心</span>
          </div>
          <div v-if="recentAlarms.length" class="recent-list">
            <div v-for="alarm in recentAlarms" :key="alarm.id" class="recent-row" @click="goAlarms">
              <span class="chip" :class="levelClass(alarm.level)">{{ levelText(alarm.level) }}</span>
              <span class="time">{{ fmtTime(alarm.detected_at) }}</span>
              <span class="where">{{ alarm.camera_name }} · {{ alarm.zone }}</span>
              <span class="mono score">{{ Number(alarm.score).toFixed(2) }}</span>
              <el-tag size="small" :type="statusType(alarm.status)">{{ statusText(alarm.status) }}</el-tag>
            </div>
          </div>
          <div v-else class="empty-block" style="padding: 12px">暂无告警记录</div>
        </div>
      </section>

      <aside class="card alarm-pane">
        <div class="section-title">
          待处理告警
          <span class="hint">{{ store.pending }} 条</span>
        </div>
        <div v-if="pendingAlarms.length === 0" class="empty-block">
          <div class="icon"><el-icon><CircleCheck /></el-icon></div>
          当前没有待处理告警，系统运行正常
        </div>
        <div v-else class="feed-list">
          <article v-for="alarm in pendingAlarms" :key="alarm.id" class="feed-card" :class="`lv${alarm.level}`">
            <div class="feed-head">
              <span class="chip" :class="levelClass(alarm.level)">{{ levelText(alarm.level) }}</span>
              <strong>{{ alarm.zone }}</strong>
              <span class="time">{{ fmtTime(alarm.detected_at) }}</span>
            </div>
            <div class="feed-main">
              <img :src="evidenceUrl(alarm.snapshot_url)" alt="告警截图" @click="goAlarms" />
              <div class="feed-info">
                <div class="zone">{{ alarm.camera_name }} · {{ alarm.elder_name || '未绑定老人' }}</div>
                <div class="meta">{{ statusText(alarm.status) }} · {{ alarm.alarm_no }}</div>
                <div class="score">score {{ Number(alarm.score).toFixed(2) }} · θ {{ alarm.features?.theta ?? '—' }}°</div>
              </div>
            </div>
            <div class="feed-actions">
              <el-button size="small" type="primary" @click="ack(alarm)">接单</el-button>
              <el-button size="small" @click="goAlarms">去处置</el-button>
            </div>
          </article>
        </div>
      </aside>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { api, evidenceUrl } from '../api'
import { store } from '../store'
import { fmtTime, levelClass, levelText, secondsText, statusText, statusType } from '../utils'

const router = useRouter()
const cameras = ref([])
const selectedId = ref(null)
const pendingAlarms = ref([])
const recentAlarms = ref([])
const summary = ref({})
const streamKey = ref(0)
const busyId = ref(null)
const clock = ref('')
let pollTimer = null
let clockTimer = null

const isAdmin = computed(() => store.user?.role === 'admin')
const selected = computed(() => cameras.value.find((item) => item.id === selectedId.value) || null)
const sourceLabel = computed(() => {
  const source = selected.value?.source || ''
  if (source === 'demo') return 'DEMO · 合成场景'
  if (source.toLowerCase().startsWith('rtsp')) return 'LIVE · RTSP'
  return 'FILE · 视频文件'
})
const stream = computed(() => {
  if (!selected.value?.running) return ''
  return `/api/cameras/${selected.value.id}/stream?token=${encodeURIComponent(store.token)}&t=${streamKey.value}`
})

function tick() {
  clock.value = new Date().toLocaleTimeString('zh-CN', { hour12: false })
}

async function load() {
  try {
    const [cameraList, summaryData, alarmPage, recentData] = await Promise.all([
      api('/api/cameras'),
      api('/api/stats/summary'),
      api('/api/alarms?status=ACTIVE&page=1&page_size=20'),
      api('/api/stats/recent')
    ])
    cameras.value = cameraList
    summary.value = summaryData
    pendingAlarms.value = alarmPage.items
    recentAlarms.value = recentData
    store.pending = alarmPage.pending
    if (!selectedId.value && cameraList.length) {
      selectedId.value = cameraList.find((item) => item.running)?.id || cameraList[0].id
    }
  } catch (error) {
    ElMessage.error(error.message)
  }
}

function selectCamera(id) {
  if (selectedId.value !== id) {
    selectedId.value = id
    streamKey.value += 1
  }
}

async function startCamera(camera) {
  busyId.value = camera.id
  try {
    await api(`/api/cameras/${camera.id}/start`, { method: 'POST' })
    ElMessage.success('检测已启动')
    await load()
    streamKey.value += 1
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    busyId.value = null
  }
}

async function stopCamera(camera) {
  busyId.value = camera.id
  try {
    await api(`/api/cameras/${camera.id}/stop`, { method: 'POST' })
    ElMessage.info('检测已停止')
    await load()
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    busyId.value = null
  }
}

async function ack(alarm) {
  try {
    await api(`/api/alarms/${alarm.id}/ack`, { method: 'POST', body: { note: '监控台接单' } })
    ElMessage.success('已接单，请尽快到场')
    await load()
  } catch (error) {
    ElMessage.error(error.message)
  }
}

function refreshStream() {
  streamKey.value += 1
}

function openSnapshot() {
  if (!selected.value) return
  window.open(`/api/cameras/${selected.value.id}/snapshot?token=${encodeURIComponent(store.token)}`, '_blank')
}

function goAlarms() {
  router.push('/alarms')
}

watch(() => store.lastAlarm, () => load())

onMounted(() => {
  tick()
  clockTimer = setInterval(tick, 1000)
  load()
  pollTimer = setInterval(load, 8000)
})

onUnmounted(() => {
  clearInterval(pollTimer)
  clearInterval(clockTimer)
})
</script>

<style scoped>
.pipeline-row {
  display: grid;
  grid-template-columns: 1fr 12px 1fr 12px 1fr 12px 1fr;
  align-items: stretch;
}
.pipeline-step {
  min-width: 0; padding: 9px 10px;
  border: 1px solid #edf0f6; border-radius: 9px; background: #fbfcff;
}
.pipeline-step span {
  display: inline-block; font-size: 8.5px; color: #2f6bff;
  letter-spacing: 0.12em; margin-bottom: 4px;
}
.pipeline-step strong { display: block; font-size: 10.5px; color: #2a3550; white-space: nowrap; }
.pipeline-step small { display: block; margin-top: 3px; font-size: 9px; color: #98a4b6; }
.pipeline-arrow { display: grid; place-items: center; color: #c3ccda; font-size: 11px; }
.recent-list { display: grid; }
.recent-row {
  display: flex; align-items: center; gap: 10px; padding: 7px 2px;
  border-bottom: 1px dashed #edf0f6; font-size: 10.5px; color: #66738a; cursor: pointer;
}
.recent-row:last-child { border-bottom: 0; }
.recent-row:hover { background: #f8faff; }
.recent-row .time { color: #98a4b6; font-family: Consolas, monospace; }
.recent-row .where { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.recent-row .score { margin-left: auto; color: #c0353a; }
@media (max-width: 700px) {
  .pipeline-row { grid-template-columns: 1fr 1fr; gap: 8px; }
  .pipeline-arrow { display: none; }
  .pipeline-step strong { white-space: normal; }
}
</style>
