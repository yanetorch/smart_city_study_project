import { reactive } from 'vue'
import api from './api'

export const auth = reactive({
  token: localStorage.getItem('token') || null,
  user: JSON.parse(localStorage.getItem('user') || 'null'),

  setToken(token) {
    this.token = token
    if (token) localStorage.setItem('token', token)
    else localStorage.removeItem('token')
  },

  logout() {
    this.setToken(null)
    this.user = null
  },

  get isAuthenticated() {
    return !!this.token
  },

  async loadUser() {
    if (!this.token) return
    try {
      const { data } = await api.get('/auth/users/me')
      this.user = data
      localStorage.setItem('user', JSON.stringify(data))
    } catch (e) {
      if (e.response?.status === 401) this.logout()
      else console.error('loadUser failed', e)
    }
  },
})