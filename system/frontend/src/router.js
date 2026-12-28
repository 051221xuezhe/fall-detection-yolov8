import { createRouter, createWebHashHistory } from 'vue-router'
import { store } from './store'
import Layout from './components/Layout.vue'
import Login from './views/Login.vue'
import Monitor from './views/Monitor.vue'
import Alarms from './views/Alarms.vue'
import Records from './views/Records.vue'
import Stats from './views/Stats.vue'
import Settings from './views/Settings.vue'

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/login', name: 'login', component: Login, meta: { title: '登录' } },
    {
      path: '/',
      component: Layout,
      redirect: '/monitor',
      children: [
        { path: 'monitor', name: 'monitor', component: Monitor, meta: { title: '实时监控', subtitle: '非接触式跌倒识别与护理告警' } },
        { path: 'alarms', name: 'alarms', component: Alarms, meta: { title: '告警中心', subtitle: '分级处置与闭环跟踪' } },
        { path: 'records', name: 'records', component: Records, meta: { title: '历史记录', subtitle: '告警检索、证据回放与导出' } },
        { path: 'stats', name: 'stats', component: Stats, meta: { title: '统计分析', subtitle: '时段分布、响应效率与误报分析' } },
        { path: 'settings', name: 'settings', component: Settings, meta: { title: '系统设置', subtitle: '判定阈值、摄像头与运行参数' } }
      ]
    },
    { path: '/:pathMatch(.*)*', redirect: '/monitor' }
  ]
})

router.beforeEach((to) => {
  if (!store.token && to.name !== 'login') return { name: 'login' }
  if (store.token && to.name === 'login') return { name: 'monitor' }
  return true
})

export default router
