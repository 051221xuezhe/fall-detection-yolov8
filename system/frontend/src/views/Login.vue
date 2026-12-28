<template>
  <div class="login-page">
    <section class="brand-panel">
      <div class="brand-top">
        <div class="brand-mark large">颐</div>
        <div>
          <div class="brand-name light">颐安守护</div>
          <div class="brand-sub light">FALL GUARD · AI</div>
        </div>
      </div>

      <div class="brand-copy">
        <div class="eyebrow">YOLOv8 · 养老机构智慧照护</div>
        <h1>让每一次跌倒<br /><em>都被及时看见</em></h1>
        <p>以既有监控为感知入口，把“发现—通知—到场”压缩到秒级。白天与夜间，走廊与房间，系统持续守候。</p>
      </div>

      <div class="brand-features">
        <div class="feature">
          <span class="feature-index">01</span>
          <div>
            <strong>轨迹级跌倒判定</strong>
            <p>不只看单帧姿态，更看下落速度、躯干倾角与卧地时长。</p>
          </div>
        </div>
        <div class="feature">
          <span class="feature-index">02</span>
          <div>
            <strong>分级告警与闭环</strong>
            <p>疑似、确认、到场、关闭全程留痕，减少夜间无效打扰。</p>
          </div>
        </div>
        <div class="feature">
          <span class="feature-index">03</span>
          <div>
            <strong>边缘可部署</strong>
            <p>YOLOv8n + 轻量规则引擎，一台普通 GPU 工作站即可承载多路。</p>
          </div>
        </div>
      </div>

      <div class="brand-foot">
        <span>计算机科学与技术 · 毕业设计</span>
        <span>2026</span>
      </div>
      <div class="brand-glow" />
    </section>

    <section class="login-panel">
      <div class="login-card">
        <div class="login-head">
          <span class="login-kicker">NURSING CONSOLE</span>
          <h2>护理工作台登录</h2>
          <p>请使用值班账号进入，系统将实时推送需要处置的告警。</p>
        </div>

        <el-form @submit.prevent="submit">
          <el-form-item>
            <el-input v-model="form.username" size="large" placeholder="用户名" :prefix-icon="User" autocomplete="username" />
          </el-form-item>
          <el-form-item>
            <el-input
              v-model="form.password"
              size="large"
              type="password"
              show-password
              placeholder="密码"
              :prefix-icon="Lock"
              autocomplete="current-password"
              @keyup.enter="submit"
            />
          </el-form-item>
          <el-button class="login-btn" type="primary" size="large" :loading="loading" native-type="submit">
            进入工作台
            <el-icon class="btn-arrow"><Right /></el-icon>
          </el-button>
        </el-form>

        <div class="demo-box">
          <div class="demo-title"><span />演示账号</div>
          <button type="button" @click="fill('admin')">
            <strong>管理员</strong><span>admin / admin123</span>
          </button>
          <button type="button" @click="fill('nurse')">
            <strong>护理员</strong><span>nurse / nurse123</span>
          </button>
        </div>

        <div class="login-note">
          系统输出的是“疑似跌倒事件”，不替代医疗诊断；所有告警均需护理员到场确认。
        </div>
        <div class="login-meta">颐安守护 v1.0.0 · 本地部署 · 数据不出院</div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Lock, Right, User } from '@element-plus/icons-vue'
import { api } from '../api'
import { store } from '../store'

const router = useRouter()
const loading = ref(false)
const form = reactive({ username: 'admin', password: 'admin123' })

function fill(role) {
  if (role === 'admin') {
    form.username = 'admin'
    form.password = 'admin123'
  } else {
    form.username = 'nurse'
    form.password = 'nurse123'
  }
}

async function submit() {
  if (!form.username.trim() || !form.password) {
    ElMessage.warning('请输入用户名和密码')
    return
  }
  loading.value = true
  try {
    const data = await api('/api/auth/login', { method: 'POST', body: form })
    store.setAuth(data.token, data.user)
    ElMessage.success(`欢迎回来，${data.user.display_name}`)
    router.replace('/monitor')
  } catch (error) {
    ElMessage.error(error.message)
  } finally {
    loading.value = false
  }
}
</script>
