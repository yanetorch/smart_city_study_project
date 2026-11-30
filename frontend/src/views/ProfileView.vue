<script setup>
import { ref, onMounted, computed } from 'vue'
import api from '../api'
import { auth } from '../store'

const loading = ref(true)
const error = ref('')

// профиль
const HIDDEN = ['hashed_password', 'password']
const safeUser = computed(() => {
  if (!auth.user) return null
  return Object.fromEntries(
    Object.entries(auth.user).filter(([k]) => !HIDDEN.includes(k))
  )
})

// брони
const reservations = ref([])
const reservationsLoading = ref(true)
const reservationsError = ref('')
const cancellingId = ref(null)
const cancelError = ref('')

async function loadReservations() {
  reservationsLoading.value = true
  reservationsError.value = ''
  try {
    const { data } = await api.get('/transport/reservations/my')
    reservations.value = data
  } catch (e) {
    reservationsError.value = e.response?.data?.detail || e.message
  } finally {
    reservationsLoading.value = false
  }
}

async function cancelReservation(r) {
  cancellingId.value = r.id
  cancelError.value = ''
  try {
    await api.post(`/transport/reservations/${r.id}/cancel`)
    reservations.value = reservations.value.filter((x) => x.id !== r.id)   // убрать из списка
  } catch (e) {
    cancelError.value = e.response?.data?.detail || e.message
  } finally {
    cancellingId.value = null
  }
}

// форматирование дат:
function fmtDate(value) {
  if (!value) return '—'
  const iso = /Z|[+-]\d{2}:\d{2}$/.test(value) ? value : value + 'Z'
  const d = new Date(iso)
  return isNaN(d.getTime()) ? '—' : d.toLocaleString('ru-RU', {
    day: '2-digit', month: '2-digit', year: 'numeric',
    hour: '2-digit', minute: '2-digit',
  })
}

function statusLabel(s) {
  return { active: 'Активна', cancelled: 'Отменена' }[s] || s
}

onMounted(async () => {
  try {
    const { data } = await api.get('/auth/users/me')
    auth.user = data
  } catch (e) {
    error.value = e.response?.data?.detail || e.message
  } finally {
    loading.value = false
  }
  await loadReservations()
})
</script>

<template>
  <div class="card">
    <h2>Профиль</h2>
    <p v-if="loading">Загрузка…</p>
    <p v-else-if="error" class="error">{{ error }}</p>
    <table v-else-if="safeUser">
      <tbody>
        <tr v-for="(v, k) in safeUser" :key="k">
          <th style="width: 200px;">{{ k }}</th>
          <td>{{ fmtDate(v) !== '—' && /^\d{4}-\d{2}-\d{2}T/.test(v) ? fmtDate(v) : v }}</td>
        </tr>
      </tbody>
    </table>
  </div>

  <div class="card" style="margin-top: 1rem;">
    <div style="display: flex; justify-content: space-between; align-items: center;">
      <h3>Мои брони</h3>
      <button @click="loadReservations">Обновить</button>
    </div>

    <p v-if="reservationsLoading">Загрузка…</p>
    <p v-else-if="reservationsError" class="error">{{ reservationsError }}</p>
    <p v-else-if="!reservations.length">Броней нет</p>

    <table v-else>
      <thead>
        <tr>
          <th>ID</th><th>Парковка</th><th>Машина</th>
          <th>Начало</th><th>Конец</th><th>Сумма</th><th>Статус</th><th></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="r in reservations" :key="r.id">
          <td>{{ r.id }}</td>
          <td>{{ r.parking_name || r.parking_id }}</td>
          <td>{{ r.car_number }}</td>
          <td>{{ fmtDate(r.start_time) }}</td>
          <td>{{ fmtDate(r.end_time) }}</td>
          <td>{{ r.total_price }} ₽</td>
          <td>{{ statusLabel(r.status) }}</td>
          <td>
            <button
              v-if="r.status === 'active'"
              :disabled="cancellingId === r.id"
              @click="cancelReservation(r)"
            >
              {{ cancellingId === r.id ? 'Отмена…' : 'Отменить' }}
            </button>
          </td>
        </tr>
      </tbody>
    </table>

    <p v-if="cancelError" class="error">{{ cancelError }}</p>
  </div>
</template>