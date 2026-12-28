<template>
  <router-view />
</template>

<script setup>
import { onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { store } from './store'

const router = useRouter()

function onExpired() {
  if (router.currentRoute.value.name !== 'login') {
    ElMessage.warning('登录状态已过期，请重新登录')
    router.replace({ name: 'login' })
  }
}

onMounted(() => window.addEventListener('auth-expired', onExpired))
onUnmounted(() => window.removeEventListener('auth-expired', onExpired))
</script>
