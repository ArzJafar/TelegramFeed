<script setup lang="ts">
import { onMounted, ref } from "vue"
import { useI18n } from "vue-i18n"
import { api, type Channel, type SyncJob } from "@/api/client"
import Icon from "@/components/Icon.vue"
import { useToast } from "@/composables/useToast"
import { useUiStore } from "@/stores/ui"
import { formatJalaliDate, formatNumber, formatTime } from "@/utils/format"
import { syncModeKey, syncStatusKey } from "@/utils/syncLabels"

const { t } = useI18n()
const ui = useUiStore()
const { show } = useToast()

const channels = ref<Channel[]>([])
const jobs = ref<SyncJob[]>([])
const loading = ref(false)
const error = ref<string | null>(null)
const syncing = ref(false)

function formatStamp(iso: string | null) {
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

function statusLabel(status: string | null) {
  const key = syncStatusKey(status)
  if (key) return t(key)
  return status || t("common.never")
}

function modeLabel(mode: string) {
  const key = syncModeKey(mode)
  return key ? t(key) : mode
}

function sourceLabel(ch: Channel) {
  if (!ch.source) return ""
  return ch.source === "mtproto" ? t("sync.sourceTelegram") : t("sync.sourceWeb")
}

async function load() {
  loading.value = true
  error.value = null
  try {
    const [st, j] = await Promise.all([api.syncStatus(), api.syncJobs(20)])
    channels.value = st.channels
    jobs.value = j
  } catch {
    error.value = t("sync.failedLoad")
  } finally {
    loading.value = false
  }
}

async function reconcile() {
  error.value = null
  syncing.value = true
  try {
    await api.syncReconcile()
    show(t("sync.requestSent"))
    setTimeout(() => void load(), 2000)
  } catch {
    error.value = t("sync.failedReconcile")
  } finally {
    syncing.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="pg-page">
    <header class="pg-head">
      <div>
        <p class="pg-eyebrow">{{ t("nav.sync") }}</p>
        <h1>{{ t("sync.title") }}</h1>
        <p class="pg-sub">{{ t("sync.subtitle") }}</p>
      </div>
      <div class="pg-head-actions">
        <button type="button" class="pg-btn pg-btn-line" :disabled="loading" @click="load">
          <Icon name="sync" :size="16" />
          {{ t("sync.refresh") }}
        </button>
        <button type="button" class="pg-btn pg-btn-primary" :disabled="syncing" @click="reconcile">
          <Icon name="sync" :size="16" />
          {{ t("sync.reconcile") }}
        </button>
      </div>
    </header>

    <p v-if="error" class="pg-alert" role="alert">{{ error }}</p>

    <div v-if="loading && !channels.length && !jobs.length" class="pg-list" aria-busy="true">
      <div v-for="n in 3" :key="n" class="pg-card pg-skeleton">
        <div class="pg-skeleton-line w-40" />
        <div class="pg-skeleton-line w-70" />
      </div>
    </div>

    <template v-else>
      <section aria-labelledby="sync-channels-title">
        <h2 id="sync-channels-title" class="pg-section-title">{{ t("sync.channelsTitle") }}</h2>
        <div v-if="!channels.length" class="pg-empty pg-empty--compact">
          <span class="pg-empty-mark" aria-hidden="true"><Icon name="channels" :size="22" /></span>
          <p>{{ t("channels.emptyTitle") }}</p>
        </div>
        <ul v-else class="pg-list">
          <li v-for="ch in channels" :key="ch.id" class="pg-card pg-sync-card">
            <div class="pg-row-main">
              <div class="pg-row-title">
                <span dir="auto">{{ ch.title }}</span>
                <span class="pg-badge" :class="`is-${statusVariant(ch.last_sync_status)}`">
                  {{ statusLabel(ch.last_sync_status) }}
                </span>
              </div>
              <div class="pg-row-meta">
                <span>{{ t("sync.statusLabel", { status: statusLabel(ch.last_sync_status) }) }}</span>
                <span v-if="ch.last_sync_at">· {{ t("sync.lastSuccess", { date: formatStamp(ch.last_sync_at) }) }}</span>
                <span v-if="sourceLabel(ch)">· {{ t("sync.sourceLabel", { source: sourceLabel(ch) }) }}</span>
              </div>
              <p v-if="ch.last_sync_error" class="pg-inline-error" role="alert">{{ ch.last_sync_error }}</p>
            </div>
          </li>
        </ul>
      </section>

      <section aria-labelledby="sync-jobs-title">
        <h2 id="sync-jobs-title" class="pg-section-title">{{ t("sync.jobsTitle") }}</h2>
        <div v-if="!jobs.length" class="pg-empty pg-empty--compact">
          <span class="pg-empty-mark" aria-hidden="true"><Icon name="clock" :size="22" /></span>
          <p>{{ t("sync.noJobs") }}</p>
        </div>
        <ul v-else class="pg-list pg-list--tight">
          <li v-for="job in jobs" :key="job.id" class="pg-card pg-job-card">
            <div class="pg-job-main">
              <span class="pg-job-meta">
                {{
                  t("sync.jobMeta", {
                    id: formatNumber(job.id, ui.locale),
                    mode: modeLabel(job.mode),
                    channel:
                      job.channel_id != null
                        ? formatNumber(job.channel_id, ui.locale)
                        : t("sync.allChannels"),
                  })
                }}
              </span>
              <span class="pg-job-time">{{ formatStamp(job.created_at) }}</span>
              <p v-if="job.error" class="pg-inline-error" role="alert">{{ job.error }}</p>
            </div>
            <span class="pg-badge" :class="`is-${statusVariant(job.status)}`">
              {{ statusLabel(job.status) }}
            </span>
          </li>
        </ul>
      </section>
    </template>
  </div>
</template>
