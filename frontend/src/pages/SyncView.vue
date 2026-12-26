<script setup lang="ts">
import { onMounted, ref } from "vue"
import { api, type Channel, type SyncJob } from "@/api/client"

const channels = ref<Channel[]>([])
const jobs = ref<SyncJob[]>([])
const loading = ref(false)
const error = ref<string | null>(null)

async function load() {
  loading.value = true
  error.value = null
  try {
    const [st, j] = await Promise.all([api.syncStatus(), api.syncJobs(20)])
    channels.value = st.channels
    jobs.value = j
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Failed"
  } finally {
    loading.value = false
  }
}

async function reconcile() {
  error.value = null
  try {
    await api.syncReconcile()
    setTimeout(load, 2000)
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Failed"
  }
}

function statusClass(s: string | null) {
  if (!s) return "bg-surface-800 text-surface-400"
  if (s === "ok") return "bg-green-500/10 text-green-300"
  if (s === "rate_limited") return "bg-yellow-500/10 text-yellow-300"
  return "bg-red-500/10 text-red-300"
}

onMounted(load)
</script>

<template>
  <div class="mx-auto max-w-4xl space-y-6 p-6">
    <div class="flex items-center justify-between">
      <h1 class="text-xl font-semibold">Synchronization</h1>
      <button @click="reconcile" class="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-dark">
        Reconcile all
      </button>
    </div>

    <div v-if="error" class="rounded-card border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300">{{ error }}</div>

    <div v-if="loading" class="text-sm text-surface-400">Loading…</div>
    <template v-else>
      <div class="space-y-3">
        <div v-for="ch in channels" :key="ch.id" class="rounded-card border border-surface-800 bg-surface-900 p-4">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="min-w-0">
              <div class="font-medium">{{ ch.title }}</div>
              <div class="text-xs text-surface-400">
                status: {{ ch.last_sync_status || "never" }}
                <span v-if="ch.last_sync_at" class="ml-2">· last success: {{ new Date(ch.last_sync_at).toLocaleString() }}</span>
                <span v-if="ch.source" class="ml-2">· source: {{ ch.source === "mtproto" ? "Telegram" : "Public web" }}</span>
                <span v-if="ch.last_sync_error" class="ml-2 text-red-300">· {{ ch.last_sync_error }}</span>
              </div>
            </div>
            <span class="rounded px-2 py-0.5 text-xs" :class="statusClass(ch.last_sync_status)">{{ ch.last_sync_status || "never" }}</span>
          </div>
        </div>
      </div>

      <div class="text-sm font-medium">Recent sync jobs</div>
      <ul class="space-y-2">
        <li v-for="job in jobs" :key="job.id" class="rounded-lg border border-surface-800 bg-surface-900 px-4 py-2 text-sm">
          <div class="flex items-center justify-between">
            <span>Job #{{ job.id }} · {{ job.mode }} · channel {{ job.channel_id ?? "all" }}</span>
            <span class="text-surface-400">{{ job.status }}</span>
          </div>
          <div v-if="job.error" class="mt-1 text-xs text-red-300">{{ job.error }}</div>
        </li>
        <li v-if="!jobs.length" class="text-sm text-surface-400">No jobs yet.</li>
      </ul>
    </template>
  </div>
</template>
