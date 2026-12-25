<script setup lang="ts">
import { onMounted, ref } from "vue"
import { RouterLink } from "vue-router"
import { api, type Channel, type Category } from "@/api/client"
import Card from "@/components/ui/Card.vue"
import Button from "@/components/ui/Button.vue"
import Input from "@/components/ui/Input.vue"
import Badge from "@/components/ui/Badge.vue"
import Icon from "@/components/Icon.vue"

const channels = ref<Channel[]>([])
const categories = ref<Category[]>([])
const username = ref("")
const category_id = ref<number | undefined>()
const description = ref("")
const loading = ref(false)
const error = ref<string | null>(null)
const syncingId = ref<number | null>(null)

const selectCls =
  "w-full rounded-input border border-surface-700 bg-surface-900 px-3 py-2 text-sm text-surface-100 transition-colors focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/40"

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
  if (!username.value.trim()) {
    error.value = "Enter a channel username or URL."
    return
  }
  try {
    await api.createChannel({
      username: username.value.trim(),
      category_id: category_id.value || null,
      description: description.value.trim() || null,
    })
    username.value = ""
    description.value = ""
    category_id.value = undefined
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
  syncingId.value = ch.id
  try {
    await api.syncChannel(ch.id)
    setTimeout(load, 2000)
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Sync failed"
  } finally {
    syncingId.value = null
  }
}

async function remove(ch: Channel) {
  if (!window.confirm(`Remove channel "${ch.title}"?`)) return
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
  <div class="mx-auto w-full max-w-4xl p-4 sm:p-6">
    <header class="mb-6">
      <h1 class="text-2xl font-semibold text-surface-100">Channels</h1>
      <p class="mt-1 text-sm text-surface-400">Manage the Telegram channels and categories in your feed.</p>
      <p class="mt-2 text-xs text-surface-500">
        Public channels are read through the public Telegram web preview (no Telegram account needed).
        Private channels and invite links need <RouterLink :to="{ name: 'telegram-setup' }" class="text-accent hover:underline">Telegram Setup (private channels only)</RouterLink>.
      </p>
    </header>

    <Card bordered class="mb-6">
      <div class="text-sm font-medium text-surface-100">Add a public channel</div>
      <p class="mt-1 text-xs text-surface-400">Use a @username or a t.me link (for example @linuxor or https://t.me/linuxor). Public channels work without API_ID/API_HASH.</p>
      <div class="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Input v-model="username" label="Username or URL" placeholder="@channel" />
        <div class="space-y-1">
          <label class="text-xs font-medium text-surface-300">Category</label>
          <select v-model="category_id" :class="selectCls">
            <option :value="undefined">None</option>
            <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option>
          </select>
        </div>
        <Input v-model="description" label="Description (optional)" placeholder="Note" />
        <div class="flex items-end">
          <Button @click="add" :disabled="loading || !username.trim()">Add channel</Button>
        </div>
      </div>
      <p v-if="error" role="alert" class="mt-3 rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-300">{{ error }}</p>
      <p class="mt-2 text-xs text-surface-500">Web preview sync fetches the latest ~20 posts per run and does not backfill full history or apply the history limit.</p>
    </Card>

    <div v-if="loading" class="space-y-3">
      <Card v-for="n in 3" :key="n" bordered>
        <div class="h-4 w-1/3 animate-pulse rounded bg-surface-800"></div>
        <div class="mt-3 h-3 w-2/3 animate-pulse rounded bg-surface-800/60"></div>
      </Card>
    </div>

    <div v-else-if="!channels.length" class="rounded-card border border-dashed border-surface-700 p-12 text-center">
      <div class="mx-auto grid h-12 w-12 place-items-center rounded-full bg-surface-800 text-surface-400">
        <Icon name="channels" :size="24" />
      </div>
      <div class="mt-3 font-medium text-surface-200">No channels yet</div>
      <div class="mt-1 text-sm text-surface-400">Add a public channel above to start syncing it.</div>
    </div>

    <div v-else class="space-y-3">
      <Card v-for="ch in channels" :key="ch.id" bordered class="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div class="min-w-0">
          <div class="flex flex-wrap items-center gap-2">
            <span class="font-medium text-surface-100">{{ ch.title }}</span>
            <span v-if="ch.username" class="text-xs text-surface-400">@{{ ch.username }}</span>
            <Badge :variant="ch.is_enabled ? 'success' : 'default'" size="sm">
              {{ ch.is_enabled ? "enabled" : "disabled" }}
            </Badge>
            <Badge variant="default" size="sm">
              {{ ch.source === "mtproto" ? "Telegram (private)" : "Public web" }}
            </Badge>
            <Badge
              v-if="ch.last_sync_status"
              :variant="ch.last_sync_status === 'ok' ? 'success' : 'warning'"
              size="sm"
            >
              {{ ch.last_sync_status }}
            </Badge>
          </div>
          <div class="mt-1 text-xs text-surface-400">
            <span v-if="ch.category_name">{{ ch.category_name }} · </span>
            last sync: {{ ch.last_sync_at ? new Date(ch.last_sync_at).toLocaleString() : "never" }}
          </div>
          <p v-if="ch.last_sync_error" role="alert" class="mt-2 rounded-lg bg-red-500/10 px-3 py-2 text-xs text-red-300">
            Sync error: {{ ch.last_sync_error }}
          </p>
          <p v-if="ch.source !== 'mtproto'" class="mt-1 text-xs text-surface-500">
            Public web preview: ~20 newest posts per sync; history limit does not apply.
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <Button variant="outline" size="sm" :loading="syncingId === ch.id" @click="sync(ch)">Sync</Button>
          <Button variant="outline" size="sm" @click="toggleEnabled(ch)">
            {{ ch.is_enabled ? "Disable" : "Enable" }}
          </Button>
          <Button variant="danger" size="sm" @click="remove(ch)">Remove</Button>
        </div>
      </Card>
    </div>
  </div>
</template>
