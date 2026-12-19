<script setup lang="ts">
import { onMounted, ref } from "vue"
import { api, type Channel, type Category } from "@/api/client"

const channels = ref<Channel[]>([])
const categories = ref<Category[]>([])
const username = ref("")
const category_id = ref<number | undefined>()
const description = ref("")
const loading = ref(false)
const error = ref<string | null>(null)

async function load() {
  loading.value = true
  error.value = null
  try {
    const [ch, cats] = await Promise.all([api.channels(), api.categories()])
    channels.value = ch
    categories.value = cats
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Failed to load"
  } finally {
    loading.value = false
  }
}

async function add() {
  error.value = null
  try {
    await api.createChannel({ username: username.value, category_id: category_id.value || null, description: description.value || null })
    username.value = ""
    description.value = ""
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Failed to add channel"
  }
}

async function toggleEnabled(ch: Channel) {
  try {
    await api.updateChannel(ch.id, { is_enabled: !ch.is_enabled })
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Failed"
  }
}

async function sync(ch: Channel) {
  try {
    await api.syncChannel(ch.id)
    setTimeout(load, 2000)
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Sync failed"
  }
}

async function remove(ch: Channel) {
  if (!confirm(`Remove channel "${ch.title}"?`)) return
  try {
    await api.deleteChannel(ch.id)
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Failed"
  }
}

onMounted(load)
</script>

<template>
  <div class="mx-auto max-w-4xl space-y-6 p-6">
    <h1 class="text-xl font-semibold">Manage Channels</h1>

    <!-- Add channel -->
    <div class="rounded-card border border-surface-800 bg-surface-900 p-4">
      <div class="text-sm font-medium">Add a public Telegram channel</div>
      <div class="mt-3 flex flex-wrap items-end gap-3">
        <div class="min-w-[240px] flex-1">
          <label class="mb-1 block text-xs text-surface-400">Username or URL</label>
          <input
            v-model="username"
            placeholder="@channel or https://t.me/channel"
            class="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm"
            @keyup.enter="add"
          />
        </div>
        <div class="min-w-[180px]">
          <label class="mb-1 block text-xs text-surface-400">Category</label>
          <select v-model="category_id" class="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm">
            <option :value="undefined">None</option>
            <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option>
          </select>
        </div>
        <div class="min-w-[200px] flex-1">
          <label class="mb-1 block text-xs text-surface-400">Description (note)</label>
          <input v-model="description" placeholder="Optional" class="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm" />
        </div>
        <button @click="add" class="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-dark">
          Add
        </button>
      </div>
      <div v-if="error" class="mt-3 rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-300">{{ error }}</div>
    </div>

    <!-- Channel list -->
    <div v-if="loading" class="text-sm text-surface-400">Loading…</div>
    <div v-else-if="!channels.length" class="rounded-card border border-dashed border-surface-700 p-10 text-center text-surface-400">
      No channels yet. Add one above.
    </div>
    <div v-else class="space-y-3">
      <div v-for="ch in channels" :key="ch.id" class="rounded-card border border-surface-800 bg-surface-900 p-4">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div class="min-w-0">
            <div class="flex items-center gap-2">
              <span class="font-medium">{{ ch.title }}</span>
              <span v-if="ch.username" class="text-xs text-surface-400">@{{ ch.username }}</span>
              <span
                class="rounded px-2 py-0.5 text-xs"
                :class="ch.is_enabled ? 'bg-green-500/10 text-green-300' : 'bg-surface-800 text-surface-400'"
              >
                {{ ch.is_enabled ? "enabled" : "disabled" }}
              </span>
              <span
                v-if="ch.last_sync_status"
                class="rounded px-2 py-0.5 text-xs"
                :class="ch.last_sync_status === 'ok' ? 'bg-green-500/10 text-green-300' : 'bg-yellow-500/10 text-yellow-300'"
              >
                {{ ch.last_sync_status }}
              </span>
            </div>
            <div class="mt-1 text-xs text-surface-400">
              <span v-if="ch.category_name">{{ ch.category_name }} · </span>
              last sync: {{ ch.last_sync_at ? new Date(ch.last_sync_at).toLocaleString() : "never" }}
              <span v-if="ch.last_sync_error" class="ml-2 text-red-300">{{ ch.last_sync_error }}</span>
            </div>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <button
              @click="sync(ch)"
              class="rounded-lg border border-surface-700 px-3 py-1.5 text-sm hover:bg-surface-800"
            >
              Sync
            </button>
            <button
              @click="toggleEnabled(ch)"
              class="rounded-lg border border-surface-700 px-3 py-1.5 text-sm hover:bg-surface-800"
            >
              {{ ch.is_enabled ? "Disable" : "Enable" }}
            </button>
            <button
              @click="remove(ch)"
              class="rounded-lg border border-red-500/30 px-3 py-1.5 text-sm text-red-300 hover:bg-red-500/10"
            >
              Remove
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
