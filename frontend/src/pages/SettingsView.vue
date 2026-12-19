<script setup lang="ts">
import { onMounted, ref } from "vue"
import { api, type Setting } from "@/api/client"

const settings = ref<Setting[]>([])
const loading = ref(false)
const error = ref<string | null>(null)
const draft = ref<Record<string, string>>({})

async function load() {
  loading.value = true
  error.value = null
  try {
    settings.value = await api.settings()
    draft.value = Object.fromEntries(settings.value.map((s) => [s.key, s.value ?? ""]))
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Failed"
  } finally {
    loading.value = false
  }
}

async function save() {
  error.value = null
  try {
    for (const s of settings.value) {
      await api.updateSetting(s.key, draft.value[s.key] ?? null)
    }
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Failed"
  }
}

onMounted(load)
</script>

<template>
  <div class="mx-auto max-w-4xl space-y-6 p-6">
    <h1 class="text-xl font-semibold">Settings</h1>

    <div v-if="error" class="rounded-card border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300">{{ error }}</div>

    <div v-if="loading" class="text-sm text-surface-400">Loading…</div>
    <div v-else class="space-y-3">
      <div v-for="s in settings" :key="s.key" class="rounded-card border border-surface-800 bg-surface-900 p-4">
        <div class="text-xs font-medium text-surface-400">{{ s.key }}</div>
        <input
          v-model="draft[s.key]"
          class="mt-2 w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm"
        />
        <div v-if="s.description" class="mt-1 text-xs text-surface-500">{{ s.description }}</div>
      </div>
      <button @click="save" class="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-dark">
        Save settings
      </button>
    </div>
  </div>
</template>
