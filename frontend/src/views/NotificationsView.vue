<script setup>
import { onMounted } from 'vue'
import { useNotifications } from '../notifications'

const { items, markRead, start } = useNotifications()

onMounted(start)

function fmtTime(s) {
  if (!s) return '—'
  const iso = /Z|[+-]\d{2}:\d{2}$/.test(s) ? s : s + 'Z'
  const d = new Date(iso)
  return isNaN(d.getTime()) ? '—' : d.toLocaleString('ru-RU')
}
</script>

<template>
  <div class="card">
    <h2>Уведомления</h2>

    <p v-if="!items.length">Нет уведомлений</p>

    <ul v-else>
      <li v-for="n in items" :key="n.id" :class="{ unread: !n.is_read }">
        <strong>{{ n.title }}</strong>
        <p>{{ n.message }}</p>
        <small>
          {{ fmtTime(n.created_at) }}
          <span v-if="n.source"> · {{ n.source }}</span>
        </small>
        <button v-if="!n.is_read" @click="markRead(n.id)">Прочитать</button>
      </li>
    </ul>
  </div>
</template>

<style scoped>
ul {
  padding: 0;
  margin: 0;
}
li {
  list-style: none;
  border-bottom: 1px solid #eee;
  padding: 0.5rem 0;
}
li.unread {
  background: #f0f8ff;
}
li p {
  margin: 0.25rem 0;
}
li small {
  color: #666;
}
li button {
  margin-top: 0.25rem;
}
</style>