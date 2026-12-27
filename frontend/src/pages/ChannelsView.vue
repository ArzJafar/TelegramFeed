<script setup lang="ts">
import { computed, onMounted, ref } from "vue"
import { RouterLink } from "vue-router"
import { useI18n } from "vue-i18n"
import { api, type Channel, type Category } from "@/api/client"
import BaseSelect from "@/components/base/BaseSelect.vue"
import Icon from "@/components/Icon.vue"
import { useUiStore } from "@/stores/ui"
import { formatJalaliDate, formatNumber, formatTime } from "@/utils/format"
import { syncStatusKey } from "@/utils/syncLabels"
import { safeAvatarUrl } from "@/utils/media"

const { t } = useI18n()
const ui = useUiStore()

const channels = ref<Channel[]>([])
const categories = ref<Category[]>([])
const username = ref("")
const categoryId = ref("")
const description = ref("")
const loading = ref(false)
const error = ref<string | null>(null)
const syncingId = ref<number | null>(null)
const busyId = ref<number | null>(null)
const adding = ref(false)

const categoryOptions = computed(() => [
  { value: "", label: t("common.none") },
  ...categories.value.map((c) => ({ value: String(c.id), label: c.name })),
])

function initialFor(title: string) {
  return [...(title || "?")][0] ?? "?"
}

function formatSync(iso: string | null) {
  if (!iso) return t("common.never")
  const date = formatJalaliDate(iso, ui.locale, {
    year: "numeric",
    month: "long",
    day: "numeric",
  })
  return `${date} · ${formatTime(iso, ui.locale)}`
}

function statusVariant(status: string | null) {
  if (!status) return "muted"
  if (status === "ok") return "ok"
  if (status === "rate_limited") return "warn"
  if (status === "pending" || status === "running") return "muted"
  return "err"
}

function statusLabel(status: string) {
  const key = syncStatusKey(status)
  return key ? t(key) : status
}

async function load() {
  loading.value = true
  error.value = null
  try {
    const [ch, cats] = await Promise.all([api.channels(), api.categories()])
    channels.value = ch
    categories.value = cats
  } catch {
    error.value = t("channels.failedLoad")
  } finally {
    loading.value = false
  }
}

async function add() {
  error.value = null
  if (!username.value.trim()) {
    error.value = t("channels.usernameRequired")
    return
  }
  adding.value = true
  try {
    await api.createChannel({
      username: username.value.trim(),
      category_id: categoryId.value ? Number(categoryId.value) : null,
      description: description.value.trim() || null,
    })
    username.value = ""
    description.value = ""
    categoryId.value = ""
    await load()
  } catch (e) {
    error.value = e instanceof Error && e.message ? e.message : t("channels.failedAdd")
  } finally {
    adding.value = false
  }
}

async function toggleEnabled(ch: Channel) {
  busyId.value = ch.id
  error.value = null
  try {
    await api.updateChannel(ch.id, { is_enabled: !ch.is_enabled })
    await load()
  } catch {
    error.value = t("channels.failedAction")
  } finally {
    busyId.value = null
  }
}

async function sync(ch: Channel) {
  syncingId.value = ch.id
  error.value = null
  try {
    await api.syncChannel(ch.id)
    setTimeout(() => void load(), 2000)
  } catch {
    error.value = t("channels.failedAction")
  } finally {
    syncingId.value = null
  }
}

async function remove(ch: Channel) {
  if (!window.confirm(t("channels.removeConfirm", { title: ch.title }))) return
  busyId.value = ch.id
  error.value = null
  try {
    await api.deleteChannel(ch.id)
    await load()
  } catch {
    error.value = t("channels.failedAction")
  } finally {
    busyId.value = null
  }
}

onMounted(load)
</script>

<template>
  <div class="pg-page">
    <header class="pg-head">
      <div>
        <p class="pg-eyebrow">{{ t("nav.feed") }}</p>
        <h1>{{ t("channels.title") }}</h1>
        <p class="pg-sub">{{ t("channels.subtitle") }}</p>
      </div>
      <RouterLink :to="{ name: 'telegram-setup' }" class="pg-btn pg-btn-line">
        <Icon name="telegram" :size="16" />
        {{ t("channels.telegramSetupLink") }}
      </RouterLink>
    </header>

    <p class="pg-notice">{{ t("channels.publicNote") }}</p>

    <section class="pg-card" aria-labelledby="add-channel-title">
      <h2 id="add-channel-title" class="pg-card-title">{{ t("channels.addTitle") }}</h2>
      <p class="pg-card-sub">{{ t("channels.addHelp") }}</p>
      <form class="pg-form-grid" @submit.prevent="add">
        <div class="pg-field">
          <label class="pg-label" for="channel-username">{{ t("channels.usernameLabel") }}</label>
          <input
            id="channel-username"
            v-model="username"
            class="pg-input"
            type="text"
            dir="ltr"
            autocomplete="off"
            :placeholder="t('channels.usernamePlaceholder')"
          />
        </div>
        <BaseSelect
          v-model="categoryId"
          :options="categoryOptions"
          :label="t('channels.categoryLabel')"
        />
        <div class="pg-field">
          <label class="pg-label" for="channel-description">{{ t("channels.descriptionLabel") }}</label>
          <input
            id="channel-description"
            v-model="description"
            class="pg-input"
            type="text"
            :placeholder="t('channels.descriptionPlaceholder')"
          />
        </div>
        <div class="pg-form-action">
          <button
            type="submit"
            class="pg-btn pg-btn-primary"
            :disabled="loading || adding || !username.trim()"
          >
            {{ adding ? t("channels.adding") : t("channels.addButton") }}
          </button>
        </div>
      </form>
      <p v-if="error" class="pg-alert" role="alert">{{ error }}</p>
      <p class="pg-hint">{{ t("channels.syncNote") }}</p>
    </section>

    <div v-if="loading" class="pg-list" aria-busy="true">
      <div v-for="n in 3" :key="n" class="pg-card pg-skeleton">
        <div class="pg-skeleton-line w-40" />
        <div class="pg-skeleton-line w-70" />
      </div>
    </div>

    <div v-else-if="!channels.length" class="pg-empty">
      <span class="pg-empty-mark" aria-hidden="true"><Icon name="channels" :size="24" /></span>
      <h2>{{ t("channels.emptyTitle") }}</h2>
      <p>{{ t("channels.emptyBody") }}</p>
    </div>

    <ul v-else class="pg-list">
      <li v-for="ch in channels" :key="ch.id" class="pg-card pg-channel-card">
        <div class="pg-channel-main">
          <div class="pg-channel-head">
            <img
              v-if="safeAvatarUrl(ch.avatar_url)"
              class="pg-avatar"
              :src="safeAvatarUrl(ch.avatar_url)"
              alt=""
              width="32"
              height="32"
              loading="lazy"
            />
            <span v-else class="pg-avatar pg-avatar--fallback" aria-hidden="true">{{ initialFor(ch.title) }}</span>
            <div class="pg-channel-title">
              <span class="pg-channel-name" dir="auto">{{ ch.title }}</span>
              <span v-if="ch.username" class="pg-channel-user" dir="ltr">@{{ ch.username }}</span>
            </div>
            <span class="pg-badge" :class="ch.is_enabled ? 'is-ok' : 'is-muted'">
              {{ ch.is_enabled ? t("common.enabled") : t("common.disabled") }}
            </span>
            <span class="pg-badge">
              {{ ch.source === "mtproto" ? t("channels.privateSource") : t("channels.publicSource") }}
            </span>
            <span
              v-if="ch.last_sync_status"
              class="pg-badge"
              :class="`is-${statusVariant(ch.last_sync_status)}`"
            >
              {{ statusLabel(ch.last_sync_status) }}
            </span>
          </div>
          <div class="pg-channel-meta">
            <span v-if="ch.category_name">{{ ch.category_name }}</span>
            <span>{{ t("channels.lastSync", { date: formatSync(ch.last_sync_at) }) }}</span>
          </div>
          <p v-if="ch.last_sync_error" class="pg-inline-error" role="alert">
            {{ t("channels.syncError", { error: ch.last_sync_error }) }}
          </p>
          <p v-if="ch.source !== 'mtproto'" class="pg-hint">{{ t("channels.webNote") }}</p>
        </div>
        <div class="pg-row-actions">
          <button
            type="button"
            class="pg-btn pg-btn-line pg-btn-sm"
            :disabled="syncingId === ch.id"
            @click="sync(ch)"
          >
            <Icon name="sync" :size="15" />
            {{ syncingId === ch.id ? t("channels.syncing") : t("channels.sync") }}
          </button>
          <button
            type="button"
            class="pg-btn pg-btn-line pg-btn-sm"
            :disabled="busyId === ch.id"
            @click="toggleEnabled(ch)"
          >
            {{ ch.is_enabled ? t("channels.disable") : t("channels.enable") }}
          </button>
          <button
            type="button"
            class="pg-btn pg-btn-danger pg-btn-sm"
            :disabled="busyId === ch.id"
            @click="remove(ch)"
          >
            <Icon name="trash" :size="15" />
            {{ t("channels.remove") }}
          </button>
        </div>
      </li>
    </ul>
  </div>
</template>
