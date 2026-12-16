import { defineStore } from "pinia"
import { computed, ref } from "vue"
import { api, type User } from "@/api/client"

export const useAuthStore = defineStore("auth", () => {
  const user = ref<User | null>(null)
  const initialized = ref(false)
  const error = ref<string | null>(null)

  const isAuthenticated = computed(() => user.value !== null)

  async function loadMe() {
    try {
      user.value = await api.me()
    } catch {
      user.value = null
    } finally {
      initialized.value = true
    }
  }

  async function login(username: string, password: string) {
    error.value = null
    const res = await api.login(username, password)
    user.value = res.user
    return res.user
  }

  async function setup(username: string, email: string | null, password: string) {
    error.value = null
    const res = await api.setup(username, email, password)
    user.value = res.user
    return res.user
  }

  async function logout() {
    try {
      await api.logout()
    } finally {
      user.value = null
    }
  }

  async function updateProfile(payload: { email?: string | null; password?: string }) {
    user.value = await api.updateMe(payload)
    return user.value
  }

  return { user, initialized, error, isAuthenticated, loadMe, login, setup, logout, updateProfile }
})
