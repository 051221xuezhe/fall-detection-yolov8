import { reactive } from 'vue'

export const store = reactive({
  token: localStorage.getItem('fg_token') || '',
  user: JSON.parse(localStorage.getItem('fg_user') || 'null'),
  wsStatus: 'offline',
  lastAlarm: null,
  pending: 0,

  setAuth(token, user) {
    this.token = token
    this.user = user
    localStorage.setItem('fg_token', token)
    localStorage.setItem('fg_user', JSON.stringify(user))
  },

  logout() {
    this.token = ''
    this.user = null
    localStorage.removeItem('fg_token')
    localStorage.removeItem('fg_user')
  }
})
