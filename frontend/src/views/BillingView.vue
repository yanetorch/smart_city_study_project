<script setup>
import { onMounted, ref } from 'vue'
import api from '../api'

const invoices = ref([])
const busy = ref(false)
const error = ref('')
let userId

async function refresh() {
  if (!userId) userId = (await api.get('/auth/users/me')).data.id
  invoices.value = (await api.get(`/billing/accounts/${userId}/invoices`)).data
}

async function update(invoice) {
  busy.value = true
  error.value = ''
  try {
    if (invoice) await api.post('/billing/payments', { invoice_id: invoice.id, amount: invoice.amount })
    await refresh()
  } catch (e) {
    error.value = e.response?.data?.detail || e.message
  } finally {
    busy.value = false
  }
}
onMounted(() => update())
</script>
<template>
  <section class="card">
    <h1>Счета и платежи</h1>
    <p v-if="error" role="alert">{{ error }}</p>
    <p v-if="busy">Обработка…</p>
    <p v-else-if="!error && !invoices.length">Счетов пока нет.</p>
    <p v-for="invoice in invoices" :key="invoice.id">
      Счёт №{{ invoice.id }} · {{ Number(invoice.amount).toFixed(2) }} ₽
      <span v-if="invoice.status === 'paid'"> · Оплачен</span>
      <button v-else :disabled="busy" @click="update(invoice)">Оплатить</button>
    </p>
  </section>
</template>
