<script setup>
import { ref, onMounted } from 'vue'
import api from '../api'
const sensors = ref([])
const sensor = ref(null)
const readings = ref([])
const value = ref(null)
const error = ref('')
const busy = ref(false)

async function update(action) {
  busy.value = true
  error.value = ''
  try {
    if (action === 'init') {
      sensors.value = (await api.get('/environment/sensors')).data
      sensor.value = sensors.value[0]?.id
    }
    if (action === 'save') {
      await api.post('/environment/sensors/data', { sensor_id: sensor.value, value: value.value })
      value.value = null
    }
    readings.value = sensor.value ? (await api.get(`/environment/sensors/${sensor.value}/data`)).data : []
  } catch (e) {
    readings.value = []
    error.value = e.response?.data?.detail || e.message
  } finally {
    busy.value = false
  }
}
onMounted(() => update('init'))
</script>
<template>
  <section class="card">
    <h1>Экологические датчики</h1>
    <p v-if="error" role="alert">{{ error }}</p>
    <template v-if="sensors.length">
      <label>Датчик <select v-model="sensor" :disabled="busy" @change="update()">
        <option v-for="s in sensors" :key="s.id" :value="s.id">{{ s.name }} — {{ s.location }}</option>
      </select></label>
      <form @submit.prevent="update('save')">
        <label>Показание <input v-model.number="value" type="number" step="any" required /></label>
        <button :disabled="busy">Записать</button>
      </form>
      <p v-if="!busy && !error && !readings.length">Показаний пока нет.</p>
      <p v-for="r in readings" :key="r.id">{{ r.timestamp.replace('T', ' ') }} UTC · {{ r.value }}</p>
    </template>
  </section>
</template>
