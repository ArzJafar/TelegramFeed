<script setup lang="ts">
import { ref } from "vue"
import { useRouter } from "vue-router"
import { useAuthStore } from "@/stores/auth"

const auth = useAuthStore()
const router = useRouter()
const username = ref("")
const password = ref("")
const error = ref<string | null>(null)
const loading = ref(false)

async function submit() {
  error.value = null
  loading.value = true
  try {
    await auth.login(username.value, password.value)
    await router.push({ name: "feed" })
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Login failed"
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="grid min-h-screen place-items-center bg-surface-950 p-6">
    <div class="w-full max-w-sm rounded-card border border-surface-800 bg-surface-900 p-6">
      <div class="mb-6 text-center">
        <div class="mx-auto mb-3 grid h-12 w-12 place-items-center rounded-xl bg-accent text-xl font-bold text-white">T</div>
        <h1 class="text-xl font-semibold">Welcome to TelegramFeed</h1>
        <p class="mt-1 text-sm text-surface-400">Sign in to your news stream</p>
      </div>

      <form @submit.prevent="submit" class="space-y-4">
        <div>
          <label class="mb-1 block text-sm text-surface-300" for="username">Username</label>
          <input
            id="username"
            v-model="username"
            type="text"
            autocomplete="username"
            required
            class="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label class="mb-1 block text-sm text-surface-300" for="password">Password</label>
          <input
            id="password"
            v-model="password"
            type="password"
            autocomplete="current-password"
            required
            class="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm"
          />
        </div>

        <div v-if="error" class="rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-300">
          {{ error }}
        </div>

        <button
          type="submit"
          :disabled="loading"
          class="w-full rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-dark disabled:opacity-50"
        >
          {{ loading ? "Signing in…" : "Sign in" }}
        </button>
      </form>
    </div>
  </div>
</template>
