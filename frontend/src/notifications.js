import { ref } from 'vue'
import api from './api'

const POLL_MS = 10000

const items = ref([])
let timer = null
let lastId = 0
let polling = false

async function poll() {
  if (polling) return
  polling = true
  try {
    const { data } = await api.get('/notification/notifications', { params: { since: lastId } })
    if (!Array.isArray(data)) return   // 304/пусто - пропускаем тик

    // защита от повторного push
    const fresh = data.filter((n) => n.id > lastId)
    if (fresh.length) {
      const isFirstLoad = lastId === 0
      const visible = isFirstLoad ? fresh.filter((n) => !n.is_read) : fresh
      items.value.push(...visible)
      lastId = Math.max(lastId, ...fresh.map((n) => n.id))
      if (!isFirstLoad) fresh.forEach((n) => showToast(n.title, n.message))
    }
  } catch {
    // 401
  } finally {
    polling = false
  }
}

function start() {
  if (timer) return
  poll()
  timer = setInterval(poll, POLL_MS)
}

function stop() {
  clearInterval(timer)
  timer = null
}

function reset() {
  items.value = []
  lastId = 0
}

async function markRead(id) {
  try {
    await api.post(`/notification/notifications/${id}/read`)
    // убираем из списка
    items.value = items.value.filter((n) => n.id !== id)
  } catch {
    // оставляем как есть
  }
}

function showToast(title, message) {
  const el = document.createElement('div')
  el.className = 'toast'
  el.innerHTML = `<strong>${title}</strong><br>${message}`
  document.body.appendChild(el)
  setTimeout(() => el.remove(), 5000)
}

export function useNotifications() {
  return { items, start, stop, reset, markRead }
}