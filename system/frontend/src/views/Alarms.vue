<template>
  <div>
    <div class="alarm-summary">
      <div class="summary-pill danger">待处理 <strong>{{ pending }}</strong> 条</div>
      <div class="summary-pill warn">本页 <strong>{{ items.length }}</strong> 条</div>
      <div class="summary-pill">筛选结果 <strong>{{ total }}</strong> 条</div>
      <div class="summary-pill" style="margin-left:auto">
        <el-icon><InfoFilled /></el-icon>
        告警需护理员确认到场后关闭，系统不替代人工判断
      </div>
    </div>

    <div class="card" style="margin-bottom: 14px">
      <div class="filters">
        <div class="segmented">
          <button v-for="item in tabs" :key="item.value" :class="{ active: tab === item.value }" @click="switchTab(item.value)">
            {{ item.label }}
          </button>
        </div>
        <el-select v-model="level" placeholder="全部等级" clearable style="width: 130px" @change="reload">
          <el-option label="一级 · 高危" :value="1" />
          <el-option label="二级 · 确认" :value="2" />
          <el-option label="三级 · 疑似" :value="3" />
        </el-select>
        <el-select v-model="cameraId" placeholder="全部摄像头" clearable style="width: 160px" @change="reload">
          <el-option v-for="camera in cameras" :key="camera.id" :label="camera.name" :value="camera.id" />
        </el-select>
        <div class="spacer" />
        <el-button @click="load"><el-icon><Refresh /></el-icon>刷新</el-button>
      </div>
    </div>

    <div v-if="tab === 'ACTIVE'">
      <div v-if="items.length" class="alarm-grid">
        <article v-for="alarm in items" :key="alarm.id" class="alarm-card">
          <div class="alarm-card-top">
            <span class="chip" :class="levelClass(alarm.level)">{{ levelText(alarm.level) }}</span>
            <span class="chip ghost">{{ statusText(alarm.status) }}</span>
            <span class="time">{{ fmtTime(alarm.detected_at) }}</span>
          </div>
          <div class="alarm-card-media" @click="openDetail(alarm)">
            <img :src="evidenceUrl(alarm.snapshot_url)" alt="告警截图" />
            <div class="info">
              <strong>{{ alarm.camera_name }} · {{ alarm.zone }}</strong>
              {{ alarm.elder_name || '未绑定老人' }}<br />
              {{ alarm.alarm_no }}<br />
              评分 {{ Number(alarm.score).toFixed(2) }} · 倾角 {{ alarm.features?.theta ?? '—' }}°<br />
              卧地 {{ alarm.features?.lying_seconds ?? '—' }} s
            </div>
          </div>
          <div class="alarm-card-actions">
            <el-button v-if="alarm.status === 'PENDING'" size="small" type="primary" @click="ack(alarm)">接单</el-button>
            <el-button v-if="alarm.status === 'ACCEPTED'" size="small" type="primary" @click="arrive(alarm)">到场</el-button>
            <el-button v-if="alarm.status === 'ARRIVED'" size="small" type="success" @click="openClose(alarm)">完成处置</el-button>
            <el-button size="small" @click="openDetail(alarm)">详情</el-button>
          </div>
        </article>
      </div>
      <div v-else class="card empty-block">
        <div class="icon"><el-icon><CircleCheck /></el-icon></div>
        当前筛选条件下没有待处理告警
      </div>
      <div v-if="total > pageSize" class="pager" style="background: transparent">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="prev, pager, next, total"
          @current-change="load"
        />
      </div>
    </div>

    <div v-else class="card">
      <div class="table-scroll">
        <el-table :data="items" style="width: 100%" @row-click="openDetail">
        <el-table-column label="等级" width="110">
          <template #default="{ row }">
            <span class="chip" :class="levelClass(row.level)">{{ levelText(row.level) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="alarm_no" label="告警编号" width="180">
          <template #default="{ row }"><span class="mono">{{ row.alarm_no }}</span></template>
        </el-table-column>
        <el-table-column prop="camera_name" label="摄像头" width="120" show-overflow-tooltip />
        <el-table-column prop="zone" label="区域" width="110" show-overflow-tooltip />
        <el-table-column label="时间" width="145">
          <template #default="{ row }">{{ fmtDate(row.detected_at) }}</template>
        </el-table-column>
        <el-table-column label="评分" width="70">
          <template #default="{ row }"><span class="mono">{{ Number(row.score).toFixed(2) }}</span></template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }"><el-tag size="small" :type="statusType(row.status)">{{ statusText(row.status) }}</el-tag></template>
        </el-table-column>
        <el-table-column prop="handler_name" label="处置人" width="90">
          <template #default="{ row }">{{ row.handler_name || '—' }}</template>
        </el-table-column>
        <el-table-column label="结果" min-width="140" show-overflow-tooltip>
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
      <div v-if="current" class="detail">
        <div class="detail-head">
          <span class="chip" :class="levelClass(current.level)">{{ levelText(current.level) }}</span>
          <span class="chip ghost">{{ statusText(current.status) }}</span>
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
          <h4>判定特征快照</h4>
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

        <div v-if="isActive(current.status)" class="detail-actions">
          <el-button v-if="current.status === 'PENDING'" type="primary" @click="ack(current)">接单</el-button>
          <el-button v-if="current.status === 'ACCEPTED'" type="primary" @click="arrive(current)">确认到场</el-button>
          <el-button v-if="current.status === 'ARRIVED'" type="success" @click="openClose(current)">完成处置</el-button>
          <el-button type="danger" plain @click="markFalse(current)">标记误报</el-button>
        </div>
      </div>
    </el-drawer>

    <el-dialog v-model="closeDialog" title="完成处置" width="min(420px, 92vw)">
      <el-form label-width="80px">
        <el-form-item label="处置结果">
          <el-select v-model="closeForm.result" style="width: 100%">
            <el-option label="已扶起，无外伤" value="已扶起，无外伤" />
            <el-option label="已扶起，轻微擦伤" value="已扶起，轻微擦伤" />
            <el-option label="已送医" value="已送医" />
            <el-option label="其他" value="其他" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="closeForm.remark" type="textarea" :rows="3" placeholder="记录现场情况，便于交接与回溯" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="closeDialog = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="closeAlarm">确认关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api, evidenceUrl } from '../api'
import { levelClass, levelText, fmtDate, fmtTime, statusText, statusType } from '../utils'

const tabs = [
  { label: '待处理', value: 'ACTIVE' },
  { label: '已处置', value: 'DONE' },
  { label: '全部', value: 'ALL' }
]
const tab = ref('ACTIVE')
const level = ref(null)
const cameraId = ref(null)
const page = ref(1)
const pageSize = 9
const items = ref([])
const total = ref(0)
const pending = ref(0)
const cameras = ref([])
const drawer = ref(false)
const current = ref(null)
const closeDialog = ref(false)
const submitting = ref(false)
const closeForm = reactive({ result: '已扶起，无外伤', remark: '' })

function isActive(status) {
  return ['PENDING', 'ACCEPTED', 'ARRIVED'].includes(status)
}

function switchTab(value) {
  tab.value = value
  page.value = 1
  load()
}

function reload() {
  page.value = 1
  load()
}

async function load() {
  const query = new URLSearchParams({ status: tab.value, page: String(page.value), page_size: String(pageSize) })
  if (level.value) query.set('level', String(level.value))
  if (cameraId.value) query.set('camera_id', String(cameraId.value))
  try {
    const data = await api(`/api/alarms?${query.toString()}`)
    items.value = data.items
    total.value = data.total
    pending.value = data.pending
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

async function openDetail(alarm) {
  try {
    current.value = await api(`/api/alarms/${alarm.id}`)
    drawer.value = true
  } catch (error) {
    ElMessage.error(error.message)
  }
}

async function refreshCurrent() {
  if (current.value) {
    try {
      current.value = await api(`/api/alarms/${current.value.id}`)
    } catch (error) {
      console.warn(error)
    }
  }
  await load()
}

async function ack(alarm) {
  try {
    await api(`/api/alarms/${alarm.id}/ack`, { method: 'POST', body: { note: '告警中心接单' } })
    ElMessage.success('已接单')
    await refreshCurrent()
  } catch (error) {
    ElMessage.error(error.message)
  }
}

async function arrive(alarm) {
  try {
    await api(`/api/alarms/${alarm.id}/arrive`, { method: 'POST', body: { note: '护理员已到场' } })
    ElMessage.success('已记录到场时间')
    await refreshCurrent()
  } catch (error) {
    ElMessage.error(error.message)
  }
}

function openClose(alarm) {
  current.value = alarm
  closeForm.result = '已扶起，无外伤'
  closeForm.remark = ''
  closeDialog.value = true
}

async function closeAlarm() {
  if (!current.value) return
  submitting.value = true
  try {
    await api(`/api/alarms/${current.value.id}/close`, {
      method: 'POST',
      body: { result: closeForm.result, remark: closeForm.remark, is_false: false }
    })
    ElMessage.success('告警已闭环')
    closeDialog.value = false
    drawer.value = false
    await load()
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    submitting.value = false
  }
}

async function markFalse(alarm) {
  try {
    await ElMessageBox.confirm('确认该事件不是跌倒？标记后会归档为难例样本。', '标记误报', {
      type: 'warning',
      confirmButtonText: '确认误报',
      cancelButtonText: '取消'
    })
    await api(`/api/alarms/${alarm.id}/false`, { method: 'POST' })
    ElMessage.success('已标记为误报')
    drawer.value = false
    await load()
  } catch (error) {
    if (error !== 'cancel') ElMessage.error(error.message || '操作取消')
  }
}

onMounted(() => {
  loadCameras()
  load()
})
</script>

<style scoped>
.segmented { display: flex; gap: 3px; padding: 3px; background: #f2f5fa; border-radius: 9px; }
.segmented button {
  border: 0; background: transparent; padding: 6px 14px; border-radius: 7px;
  font-size: 11px; color: #66738a; cursor: pointer;
}
.segmented button.active { background: #fff; color: #1d4ed8; box-shadow: 0 2px 6px rgba(17, 32, 64, 0.08); font-weight: 600; }
.alarm-card-media { cursor: pointer; }
.el-table__row { cursor: pointer; }
.drawer-close {
  margin-left: 8px; width: 26px; height: 26px; border: 1px solid #e6ebf4;
  border-radius: 7px; background: #fff; color: #7a8699; cursor: pointer;
  display: grid; place-items: center;
}
.drawer-close:hover { color: #1d4ed8; border-color: #b9ccff; }
@media (max-width: 640px) {
  .detail-actions {
    position: sticky;
    bottom: -20px;
    z-index: 5;
    background: #fff;
    padding: 10px 0 14px;
    box-shadow: 0 -10px 22px rgba(17, 32, 64, 0.07);
  }
}
</style>
