import { store } from './store'

export async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) }
  const config = { ...options, headers }
  if (store.token) headers.Authorization = `Bearer ${store.token}`
  if (options.body && !(options.body instanceof FormData)) {
    headers['Content-Type'] = 'application/json'
    config.body = JSON.stringify(options.body)
  }
  const response = await fetch(path, config)
  if (response.status === 401) {
    store.logout()
    window.dispatchEvent(new Event('auth-expired'))
    throw new Error('登录已过期')
  }
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = data.detail
    throw new Error(typeof detail === 'string' ? detail : '请求失败，请稍后重试')
  }
  return data
}

export function streamUrl(cameraId) {
  return `/api/cameras/${cameraId}/stream?token=${encodeURIComponent(store.token)}&t=${Date.now()}`
}

export function snapshotUrl(cameraId) {
  return `/api/cameras/${cameraId}/snapshot?token=${encodeURIComponent(store.token)}&t=${Date.now()}`
}

export function evidenceUrl(url) {
  if (!url) return ''
  const separator = url.includes('?') ? '&' : '?'
  return `${url}${separator}token=${encodeURIComponent(store.token)}`
}
