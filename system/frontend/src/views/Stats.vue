<template>
  <div>
    <div class="kpi-grid">
      <div class="kpi" style="--kpi-color:#2f6bff;--kpi-soft:#eaf0ff">
        <div class="kpi-icon"><el-icon :size="22"><DataLine /></el-icon></div>
        <div class="kpi-body">
          <div class="label">今日告警</div>
          <div class="value">{{ summary.today_total ?? 0 }}<small>条</small></div>
          <div class="sub">近 7 日趋势见下方</div>
        </div>
      </div>
      <div class="kpi" style="--kpi-color:#e5484d;--kpi-soft:#fdeeee">
        <div class="kpi-icon"><el-icon :size="22"><Bell /></el-icon></div>
        <div class="kpi-body">
          <div class="label">待处理</div>
          <div class="value">{{ summary.pending ?? 0 }}<small>条</small></div>
          <div class="sub">含待接单 / 已接单 / 已到场</div>
        </div>
      </div>
      <div class="kpi" style="--kpi-color:#e79a16;--kpi-soft:#fff6e4">
        <div class="kpi-icon"><el-icon :size="22"><Timer /></el-icon></div>
        <div class="kpi-body">
          <div class="label">平均响应</div>
          <div class="value">{{ secondsText(summary.avg_response_seconds ?? null) }}</div>
          <div class="sub">到场平均 {{ secondsText(summary.avg_arrival_seconds ?? null) }}</div>
        </div>
      </div>
      <div class="kpi" style="--kpi-color:#1f9d6b;--kpi-soft:#e9f8f1">
        <div class="kpi-icon"><el-icon :size="22"><PieChart /></el-icon></div>
        <div class="kpi-body">
          <div class="label">误报率</div>
          <div class="value">{{ (summary.false_rate ?? 0).toFixed(1) }}<small>%</small></div>
          <div class="sub">已闭环 {{ summary.closed_today ?? 0 }} 条</div>
        </div>
      </div>
    </div>

    <div class="chart-grid" style="margin-bottom: 14px">
      <div class="card chart-card">
        <h3>近 7 日告警趋势</h3>
        <p>按检测日期统计，用于观察夜间与周末的告警波动</p>
        <div ref="trendEl" class="chart tall" />
      </div>
      <div class="card chart-card">
        <h3>告警等级构成</h3>
        <p>一级需电话与现场声光，二级推送护理端，三级仅列表提示</p>
        <div ref="levelEl" class="chart tall" />
      </div>
    </div>

    <div class="chart-grid">
      <div class="card chart-card">
        <h3>24 小时时段分布</h3>
        <p>跌倒高发于夜间起床与清晨如厕时段，可作为排班参考</p>
        <div ref="hoursEl" class="chart" />
      </div>
      <div class="card chart-card">
        <h3>区域告警分布</h3>
        <p>结合床位、走廊、卫生间等 ROI 统计高风险点位</p>
        <div ref="zoneEl" class="chart" />
      </div>
    </div>

    <div class="card" style="margin-top: 14px; padding: 16px 18px">
      <div class="section-title">最近告警 <span class="hint">用于快速回看与交接班</span></div>
      <el-table :data="recent" style="width: 100%" @row-click="goRecords">
        <el-table-column label="等级" width="118">
          <template #default="{ row }"><span class="chip" :class="levelClass(row.level)">{{ levelText(row.level) }}</span></template>
        </el-table-column>
        <el-table-column prop="camera_name" label="摄像头" width="140" />
        <el-table-column prop="zone" label="区域" width="130" />
        <el-table-column label="时间" width="160">
          <template #default="{ row }">{{ fmtDate(row.detected_at) }}</template>
        </el-table-column>
        <el-table-column label="评分" width="80">
          <template #default="{ row }"><span class="mono">{{ Number(row.score).toFixed(2) }}</span></template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }"><el-tag size="small" :type="statusType(row.status)">{{ statusText(row.status) }}</el-tag></template>
        </el-table-column>
        <el-table-column label="老人" min-width="90">
          <template #default="{ row }">{{ row.elder_name || '—' }}</template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup>
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import * as echarts from 'echarts'
import { api } from '../api'
import { fmtDate, levelClass, levelText, secondsText, statusText, statusType } from '../utils'

const router = useRouter()
const summary = ref({})
const recent = ref([])
const trendEl = ref(null)
const levelEl = ref(null)
const hoursEl = ref(null)
const zoneEl = ref(null)
const charts = []
let resizeHandler = null

const axisStyle = {
  axisLine: { lineStyle: { color: '#dfe5ef' } },
  axisTick: { show: false },
  axisLabel: { color: '#8b97a9', fontSize: 10 }
}

function makeChart(element, option) {
  if (!element) return
  const chart = echarts.init(element)
  chart.setOption(option)
  charts.push(chart)
}

function render(trend, hours, levels, zones) {
  makeChart(trendEl.value, {
    tooltip: { trigger: 'axis' },
    grid: { left: 38, right: 18, top: 24, bottom: 30 },
    xAxis: { type: 'category', data: trend.labels, boundaryGap: false, ...axisStyle },
    yAxis: { type: 'value', minInterval: 1, splitLine: { lineStyle: { color: '#eef2f8' } }, axisLabel: axisStyle.axisLabel },
    series: [{
      type: 'line',
      data: trend.values,
      smooth: true,
      symbol: 'circle',
      symbolSize: 6,
      lineStyle: { width: 3, color: '#2f6bff' },
      itemStyle: { color: '#2f6bff', borderWidth: 2, borderColor: '#fff' },
      areaStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: 'rgba(47,107,255,0.26)' },
          { offset: 1, color: 'rgba(47,107,255,0.02)' }
        ])
      }
    }]
  })

  const levelData = [
    { value: levels.values[0], name: '一级 · 高危', itemStyle: { color: '#e5484d' } },
    { value: levels.values[1], name: '二级 · 确认', itemStyle: { color: '#e79a16' } },
    { value: levels.values[2], name: '三级 · 疑似', itemStyle: { color: '#2f6bff' } }
  ].filter((item) => item.value > 0)

  makeChart(levelEl.value, {
    tooltip: { trigger: 'item', formatter: '{b}<br/>{c} 条（{d}%）' },
    legend: { bottom: 0, icon: 'circle', itemWidth: 8, itemHeight: 8, textStyle: { color: '#66738a', fontSize: 10 } },
    series: [{
      type: 'pie',
      radius: ['46%', '68%'],
      center: ['50%', '44%'],
      avoidLabelOverlap: true,
      itemStyle: { borderColor: '#fff', borderWidth: 3, borderRadius: 6 },
      label: { show: true, formatter: (params) => (params.value > 0 ? params.value : ''), color: '#66738a', fontSize: 11 },
      data: levelData.length ? levelData : [{ value: 1, name: '暂无数据', itemStyle: { color: '#dbe3f1' } }]
    }]
  })

  makeChart(hoursEl.value, {
    tooltip: { trigger: 'axis' },
    grid: { left: 38, right: 16, top: 22, bottom: 30 },
    xAxis: { type: 'category', data: hours.labels, ...axisStyle, axisLabel: { ...axisStyle.axisLabel, interval: 1 } },
    yAxis: { type: 'value', minInterval: 1, splitLine: { lineStyle: { color: '#eef2f8' } }, axisLabel: axisStyle.axisLabel },
    series: [{
      type: 'bar',
      data: hours.values,
      barWidth: '52%',
      itemStyle: {
        borderRadius: [4, 4, 0, 0],
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: '#4d7fff' },
          { offset: 1, color: '#b9ccff' }
        ])
      }
    }]
  })

  const zoneLabels = zones.labels.length ? zones.labels : ['暂无数据']
  const zoneValues = zones.values.length ? zones.values : [0]
  makeChart(zoneEl.value, {
    tooltip: { trigger: 'axis' },
    grid: { left: 74, right: 34, top: 18, bottom: 26 },
    xAxis: { type: 'value', minInterval: 1, splitLine: { lineStyle: { color: '#eef2f8' } }, axisLabel: axisStyle.axisLabel },
    yAxis: { type: 'category', data: zoneLabels, axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: '#66738a', fontSize: 10 } },
    series: [{
      type: 'bar',
      data: zoneValues,
      barWidth: 14,
      itemStyle: {
        borderRadius: [0, 6, 6, 0],
        color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
          { offset: 0, color: '#8fb0ff' },
          { offset: 1, color: '#2f6bff' }
        ])
      }
    }]
  })
}

function goRecords() {
  router.push('/records')
}

onMounted(async () => {
  try {
    const [summaryData, trend, hours, levels, zones, recentData] = await Promise.all([
      api('/api/stats/summary'),
      api('/api/stats/trend?days=7'),
      api('/api/stats/hours'),
      api('/api/stats/levels'),
      api('/api/stats/zones'),
      api('/api/stats/recent')
    ])
    summary.value = summaryData
    recent.value = recentData
    await nextTick()
    render(trend, hours, levels, zones)
    resizeHandler = () => charts.forEach((chart) => chart.resize())
    window.addEventListener('resize', resizeHandler)
  } catch (error) {
    console.error(error)
  }
})

onUnmounted(() => {
  window.removeEventListener('resize', resizeHandler)
  charts.forEach((chart) => chart.dispose())
})
</script>
