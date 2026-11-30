<script setup>
import { useRouter } from 'vue-router'
import { auth } from './store'

const router = useRouter()

function logout() {
  auth.logout()
  router.push('/login')
}
</script>

<template>
  <nav>
    <router-link to="/vehicles">Транспорт</router-link>
    <router-link to="/parking">Парковки</router-link>
    <router-link to="/issues">ЖКХ</router-link>
    <router-link to="/sensors">Датчики</router-link>
    <router-link to="/payments">Платежи</router-link>
    <span class="spacer"></span>
    <template v-if="auth.isAuthenticated">
      <router-link to="/notifications"> Уведомления </router-link>
      <router-link to="/profile">Профиль</router-link>
      <button @click="logout">Выйти</button>
    </template>
    <template v-else>
      <router-link to="/login">Вход</router-link>
      <router-link to="/register">Регистрация</router-link>
    </template>
  </nav>
</template>

<style scoped>
  .badge {
    background: #e74c3c; color: #fff; border-radius: 10px;
    padding: 0 6px; font-size: 0.75rem; margin-left: 4px;
  }
</style>