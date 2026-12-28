<template>
  <div class="settings-grid">
    <div>
      <div class="card settings-card">
        <h3>跌倒判定阈值</h3>
        <p class="desc">
          修改后立即作用于所有运行中的摄像头。建议先在验证集上网格搜索，再冻结参数；测试集只用于最终评估。
        </p>
        <div class="threshold-grid">
          <div v-for="item in thresholdItems" :key="item.key" class="threshold-item">
            <div class="label">
              <span>{{ item.label }}</span>
              <strong>{{ form[item.key] }}</strong>
            </div>
            <el-input-number
              v-model="form[item.key]"
              :min="item.min"
              :max="item.max"
              :step="item.step"
              :precision="item.precision"
              size="small"
              controls-position="right"
              style="width: 100%"
            />
            <div class="hint">{{ item.hint }}</div>
          </div>
        </div>
        <div style="display:flex; gap:10px; margin-top:16px">
          <el-button type="primary" :loading="saving" :disabled="!isAdmin" @click="saveSettings">
            保存阈值
          </el-button>
          <el-button @click="resetSettings">恢复默认</el-button>
          <span v-if="!isAdmin" style="font-size:10px;color:#98a4b6;align-self:center">仅管理员可修改</span>
        </div>
      </div>

      <div class="card settings-card" style="margin-top:14px">
        <h3>摄像头与区域</h3>
        <p class="desc">区域 ROI 以多边形点集表示，risk 越高代表跌倒风险越大；床位区默认低风险以抑制躺卧误报。</p>
        <el-table :data="cameras" style="width:100%">
          <el-table-column prop="name" label="名称" width="130" />
          <el-table-column prop="location" label="位置" width="130" />
          <el-table-column label="状态" width="90">
            <template #default="{ row }">
              <span class="chip" :class="row.running ? 'ok' : 'ghost'">{{ row.running ? '运行中' : '已停止' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="FPS" width="65">
            <template #default="{ row }"><span class="mono">{{ row.fps.toFixed(1) }}</span></template>
          </el-table-column>
          <el-table-column label="操作" min-width="180">
            <template #default="{ row }">
              <el-button size="small" @click="editCamera(row)">配置</el-button>
              <el-button v-if="row.running" size="small" type="warning" plain @click="toggleCamera(row, false)">停止</el-button>
              <el-button v-else size="small" type="primary" plain @click="toggleCamera(row, true)">启动</el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </div>

    <div>
      <div class="card settings-card">
        <h3>系统信息</h3>
        <p class="desc">当前运行环境与模型版本，答辩演示时可直接展示。</p>
        <div class="info-list">
          <div class="info-row"><span>系统版本</span><strong>v{{ info.version }}</strong></div>
          <div class="info-row"><span>检测模型</span><strong>{{ info.model }}</strong></div>
          <div class="info-row"><span>运行模式</span><strong>{{ info.demo_mode ? '演示场景 + 可接入 RTSP' : '真实摄像头' }}</strong></div>
          <div class="info-row"><span>摄像头</span><strong>{{ info.running }} / {{ info.cameras }} 路运行</strong></div>
          <div class="info-row"><span>推理设备</span><strong>CPU / RTX 4060（可切换）</strong></div>
          <div class="info-row"><span>告警通道</span><strong>WebSocket + 站内通知</strong></div>
          <div class="info-row"><span>数据存储</span><strong>SQLite（可切 MySQL 8.0）</strong></div>
        </div>
        <div class="about-box">
          <strong>算法说明</strong><br />
          当前默认加载 YOLOv8n 的 fall / non-fall 二分类权重
          <span class="mono">backend/weights/fall_v1.pt</span>，跌倒结论由轨迹状态机结合宽高比、速度、倾角和卧地时长给出；接入视频文件或 RTSP 后无需改业务代码。
        </div>
      </div>

      <div class="card settings-card" style="margin-top:14px">
        <h3>在住老人</h3>
        <p class="desc">床位、护理等级与摄像头绑定，告警时自动带出老人信息。</p>
        <el-table :data="elders" style="width:100%">
          <el-table-column prop="name" label="姓名" width="80" />
          <el-table-column prop="bed" label="床位" width="80" />
          <el-table-column label="护理等级" width="90">
            <template #default="{ row }">{{ row.care_level }} 级</template>
          </el-table-column>
          <el-table-column label="说明" min-width="120">
            <template #default="{ row }">{{ row.notes || '—' }}</template>
          </el-table-column>
        </el-table>
      </div>
    </div>

    <el-dialog v-model="cameraDialog" title="摄像头配置" width="min(520px, 92vw)">
      <el-form v-if="editing" label-width="86px">
        <el-form-item label="名称"><el-input v-model="editing.name" /></el-form-item>
        <el-form-item label="位置"><el-input v-model="editing.location" /></el-form-item>
        <el-form-item label="视频源">
          <el-input v-model="editing.source" placeholder="demo 或 rtsp://..." />
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="editing.enabled" />
        </el-form-item>
        <el-form-item label="区域 JSON">
          <el-input v-model="zonesText" type="textarea" :rows="9" class="zone-editor" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="cameraDialog = false">取消</el-button>
        <el-button type="primary" :loading="cameraSaving" @click="saveCamera">保存并重启</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '../api'
import { store } from '../store'

const isAdmin = computed(() => store.user?.role === 'admin')
const saving = ref(false)
const settings = ref({ values: {}, cameras: 0, running: 0, model: '', demo_mode: true, version: '' })
const info = computed(() => settings.value)
const cameras = ref([])
const elders = ref([])
const cameraDialog = ref(false)
const cameraSaving = ref(false)
const editing = ref(null)
const zonesText = ref('')

const defaults = {
  score_confirm: 0.72,
  score_suspect: 0.52,
  drop_speed: 1.05,
  drop_ratio: 0.26,
  lying_seconds: 0.9,
  cooldown_seconds: 15.0,
  dedupe_seconds: 30.0,
  target_fps: 8.0
}

const form = reactive({ ...defaults })

const thresholdItems = [
  { key: 'score_confirm', label: '确认评分阈值', min: 0.5, max: 0.95, step: 0.01, precision: 2, hint: 'S ≥ 该值且卧地达标时确认告警' },
  { key: 'score_suspect', label: '疑似评分阈值', min: 0.3, max: 0.8, step: 0.01, precision: 2, hint: '低于确认值、高于该值时仅列表提示' },
  { key: 'drop_speed', label: '下落速度阈值', min: 0.4, max: 3, step: 0.05, precision: 2, hint: '单位：身高 / 秒，越大越不敏感' },
  { key: 'drop_ratio', label: '重心下降比', min: 0.1, max: 0.8, step: 0.01, precision: 2, hint: '相对自身身高的下降比例' },
  { key: 'lying_seconds', label: '卧地持续时长', min: 0.3, max: 3, step: 0.1, precision: 1, hint: '单位：秒，用于排除蹲下又站起' },
  { key: 'cooldown_seconds', label: '同轨迹冷却', min: 5, max: 120, step: 1, precision: 0, hint: '同一目标两次告警的最小间隔' },
  { key: 'dedupe_seconds', label: '告警去重窗口', min: 10, max: 180, step: 1, precision: 0, hint: '同一摄像头内的重复事件合并' },
  { key: 'target_fps', label: '处理帧率', min: 2, max: 15, step: 1, precision: 0, hint: '抽帧频率，越高越灵敏但更耗算力' }
]

async function loadSettings() {
  try {
    settings.value = await api('/api/settings')
    Object.assign(form, settings.value.values)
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

async function loadElders() {
  try {
    elders.value = await api('/api/elders')
  } catch (error) {
    console.warn(error)
  }
}

async function saveSettings() {
  saving.value = true
  try {
    const payload = {}
    for (const key of Object.keys(defaults)) payload[key] = Number(form[key])
    settings.value = await api('/api/settings', { method: 'PUT', body: { values: payload } })
    ElMessage.success('阈值已保存并即时生效')
    await loadSettings()
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    saving.value = false
  }
}

function resetSettings() {
  Object.assign(form, defaults)
  ElMessage.info('已恢复默认值，点击保存后生效')
}

function editCamera(camera) {
  editing.value = { ...camera }
  zonesText.value = JSON.stringify(camera.zones || [], null, 2)
  cameraDialog.value = true
}

async function saveCamera() {
  if (!editing.value) return
  let zones
  try {
    zones = JSON.parse(zonesText.value || '[]')
    if (!Array.isArray(zones)) throw new Error('区域必须是数组')
  } catch (error) {
    ElMessage.error(`区域 JSON 格式错误：${error.message}`)
    return
  }
  cameraSaving.value = true
  try {
    await api(`/api/cameras/${editing.value.id}`, {
      method: 'PUT',
      body: {
        name: editing.value.name,
        location: editing.value.location,
        source: editing.value.source,
        enabled: editing.value.enabled,
        zones
      }
    })
    ElMessage.success('配置已保存，检测服务已重启')
    cameraDialog.value = false
    await Promise.all([loadCameras(), loadSettings()])
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    cameraSaving.value = false
  }
}

async function toggleCamera(camera, enabled) {
  try {
    await api(`/api/cameras/${camera.id}/${enabled ? 'start' : 'stop'}`, { method: 'POST' })
    ElMessage.success(enabled ? '已启动检测' : '已停止检测')
    await Promise.all([loadCameras(), loadSettings()])
  } catch (error) {
    ElMessage.error(error.message)
  }
}

onMounted(() => {
  loadSettings()
  loadCameras()
  loadElders()
})
</script>
