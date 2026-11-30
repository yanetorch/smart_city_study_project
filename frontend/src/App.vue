<script setup>
import { onMounted, onUnmounted, watch } from 'vue'
import NavBar from './NavBar.vue'
import { auth } from './store'
import { useNotifications } from './notifications'

onMounted(() => {
  auth.loadUser()
})

const { start, stop, reset } = useNotifications()

watch(
  () => auth.token,
  (t) => {
    if (t) {
      start()
    } else {
      stop()
      reset()
    }
  },
  { immediate: true },
)

onUnmounted(stop)
</script>

<template>
  <NavBar />
  <div class="container">
    <router-view />
  </div>
</template>