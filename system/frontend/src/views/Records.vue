<template>
  <div>
    <div class="card" style="margin-bottom: 14px">
      <div class="filters">
        <el-date-picker
          v-model="range"
          type="daterange"
          range-separator="至"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
          value-format="YYYY-MM-DD"
          style="width: 260px"
          @change="reload"
        />
        <el-select v-model="level" placeholder="全部等级" clearable style="width: 130px" @change="reload">
          <el-option label="一级 · 高危" :value="1" />
          <el-option label="二级 · 确认" :value="2" />
          <el-option label="三级 · 疑似" :value="3" />
        </el-select>
        <el-select v-model="cameraId" placeholder="全部摄像头" clearable style="width: 160px" @change="reload">
          <el-option v-for="camera in cameras" :key="camera.id" :label="camera.name" :value="camera.id" />
        </el-select>
        <el-select v-model="status" placeholder="全部状态" clearable style="width: 130px" @change="reload">
          <el-option label="待接单" value="PENDING" />
          <el-option label="已接单" value="ACCEPTED" />
          <el-option label="已到场" value="ARRIVED" />
          <el-option label="已关闭" value="CLOSED" />
          <el-option label="误报" value="FALSE_ALARM" />
        </el-select>
        <div class="spacer" />
        <el-button @click="load"><el-icon><Refresh /></el-icon>查询</el-button>
        <el-button type="primary" plain @click="exportCsv"><el-icon><Download /></el-icon>导出本页</el-button>
      </div>
    </div>

    <div class="card">
      <div class="section-title" style="padding: 14px 18px 0; margin-bottom: 6px">
        告警台账
        <span class="hint">共 {{ total }} 条 · 点击行查看证据与处置时间轴</span>
      </div>
      <div class="table-scroll">
        <el-table :data="items" style="width: 100%" @row-click="openDetail">
        <el-table-column label="等级" width="105">
          <template #default="{ row }">
            <span class="chip" :class="levelClass(row.level)">{{ levelText(row.level) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="alarm_no" label="告警编号" width="180">
          <template #default="{ row }"><span class="mono">{{ row.alarm_no }}</span></template>
        </el-table-column>
        <el-table-column label="时间" width="145">
          <template #default="{ row }">{{ fmtDate(row.detected_at) }}</template>
        </el-table-column>
        <el-table-column prop="camera_name" label="摄像头" width="110" show-overflow-tooltip />
        <el-table-column prop="zone" label="区域" width="110" show-overflow-tooltip />
        <el-table-column label="老人" width="75">
          <template #default="{ row }">{{ row.elder_name || '—' }}</template>
        </el-table-column>
        <el-table-column label="评分" width="65">
          <template #default="{ row }"><span class="mono">{{ Number(row.score).toFixed(2) }}</span></template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }"><el-tag size="small" :type="statusType(row.status)">{{ statusText(row.status) }}</el-tag></template>
        </el-table-column>
        <el-table-column label="处置人" width="90">
          <template #default="{ row }">{{ row.handler_name || '—' }}</template>
        </el-table-column>
        <el-table-column label="处置结果" min-width="140" show-overflow-tooltip>
          <template #default="{ row }">{{ row.handle_result || '—' }}</template>
        </el-table-column>
      </el-table>
      </div>
      <div class="pager">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="prev, pager, next, total"
          @current-change="load"
        />
      </div>
    </div>

    <el-drawer v-model="drawer" size="min(540px, 100vw)" :with-header="false" destroy-on-close>
      <div v-if="current">
        <div class="detail-head">
          <span class="chip" :class="levelClass(current.level)">{{ levelText(current.level) }}</span>
          <el-tag size="small" :type="statusType(current.status)">{{ statusText(current.status) }}</el-tag>
          <span class="mono" style="margin-left:auto;font-size:10px;color:#98a4b6">{{ current.alarm_no }}</span>
          <button class="drawer-close" @click="drawer = false"><el-icon><Close /></el-icon></button>
        </div>
        <img class="detail-media" :src="evidenceUrl(current.snapshot_url)" alt="告警证据" />
        <div class="detail-grid">
          <div class="detail-row"><span>摄像头</span><strong>{{ current.camera_name }}</strong></div>
          <div class="detail-row"><span>区域</span><strong>{{ current.zone }}</strong></div>
          <div class="detail-row"><span>关联老人</span><strong>{{ current.elder_name || '未绑定' }}</strong></div>
          <div class="detail-row"><span>告警等级</span><strong>{{ levelText(current.level) }}</strong></div>
          <div class="detail-row"><span>检测时间</span><strong>{{ fmtDate(current.detected_at) }}</strong></div>
          <div class="detail-row"><span>接单时间</span><strong>{{ fmtDate(current.accepted_at) }}</strong></div>
          <div class="detail-row"><span>到场时间</span><strong>{{ fmtDate(current.arrived_at) }}</strong></div>
          <div class="detail-row"><span>关闭时间</span><strong>{{ fmtDate(current.closed_at) }}</strong></div>
          <div class="detail-row"><span>处置人</span><strong>{{ current.handler_name || '—' }}</strong></div>
          <div class="detail-row"><span>处置结果</span><strong>{{ current.handle_result || '—' }}</strong></div>
        </div>

        <div class="feature-box">
          <h4>判定依据</h4>
          <div class="feature-chips">
            <span>score {{ Number(current.score).toFixed(2) }}</span>
            <span>aspect {{ current.features?.aspect ?? '—' }}</span>
            <span>theta {{ current.features?.theta ?? '—' }}°</span>
            <span>drop {{ current.features?.drop ?? '—' }}</span>
            <span>speed {{ current.features?.speed ?? '—' }}</span>
            <span>lying {{ current.features?.lying_seconds ?? '—' }}s</span>
            <span>zone risk {{ current.features?.risk ?? '—' }}</span>
          </div>
        </div>

        <div v-if="current.logs?.length" class="log-list">
          <div v-for="(log, index) in current.logs" :key="index" class="log-item">
            <span class="dot" />
            <span>{{ log.action }} {{ log.note }}</span>
            <time>{{ fmtDate(log.created_at) }}</time>
          </div>
        </div>

        <div v-if="current.is_false" class="about-box" style="margin-top: 16px">
          该记录已被护理员标记为误报，截图与特征已进入难例池，可用于后续阈值调整与再训练。
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api, evidenceUrl } from '../api'
import { downloadCsv, fmtDate, levelClass, levelText, statusText, statusType } from '../utils'

const range = ref([])
const level = ref(null)
const cameraId = ref(null)
const status = ref(null)
const page = ref(1)
const pageSize = 15
const items = ref([])
const total = ref(0)
const cameras = ref([])
const drawer = ref(false)
const current = ref(null)

function reload() {
  page.value = 1
  load()
}

async function load() {
  const query = new URLSearchParams({ page: String(page.value), page_size: String(pageSize) })
  if (status.value) query.set('status', status.value)
  if (level.value) query.set('level', String(level.value))
  if (cameraId.value) query.set('camera_id', String(cameraId.value))
  if (range.value?.length === 2) {
    query.set('start', range.value[0])
    query.set('end', range.value[1])
  }
  try {
    const data = await api(`/api/alarms?${query.toString()}`)
    items.value = data.items
    total.value = data.total
  } catch (error) {
    ElMessage.error(error.message)
  }
}

async function loadCameras() {
  try {
    cameras.value = await api('/api/cameras')
  } catch (error) {
    console.warn(error)
  }
}

async function openDetail(row) {
  try {
    current.value = await api(`/api/alarms/${row.id}`)
    drawer.value = true
  } catch (error) {
    ElMessage.error(error.message)
  }
}

function exportCsv() {
  if (!items.value.length) {
    ElMessage.warning('当前页没有可导出的记录')
    return
  }
  const header = ['告警编号', '等级', '时间', '摄像头', '区域', '老人', '评分', '状态', '处置人', '结果']
  const rows = items.value.map((row) => [
    row.alarm_no,
    levelText(row.level),
    fmtDate(row.detected_at),
    row.camera_name,
    row.zone,
    row.elder_name || '',
    Number(row.score).toFixed(2),
    statusText(row.status),
    row.handler_name || '',
    row.handle_result || ''
  ])
  downloadCsv(`告警台账_${new Date().toISOString().slice(0, 10)}.csv`, [header, ...rows])
}

onMounted(() => {
  loadCameras()
  load()
})
</script>

<style scoped>
.el-table__row { cursor: pointer; }
.drawer-close {
  margin-left: 8px; width: 26px; height: 26px; border: 1px solid #e6ebf4;
  border-radius: 7px; background: #fff; color: #7a8699; cursor: pointer;
  display: grid; place-items: center;
}
.drawer-close:hover { color: #1d4ed8; border-color: #b9ccff; }
</style>
