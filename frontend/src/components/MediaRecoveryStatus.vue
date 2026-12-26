<script setup lang="ts">
import { computed, onMounted } from "vue"
import { useI18n } from "vue-i18n"
import Icon from "@/components/Icon.vue"
import { useUiStore } from "@/stores/ui"
import { useMediaRecoveryStore } from "@/stores/mediaRecovery"
import { formatJalaliDate, formatNumber, formatTime } from "@/utils/format"

const { t } = useI18n()
const ui = useUiStore()
const store = useMediaRecoveryStore()

const lastActivity = computed(() => {
  const job = store.jobs[0]
  if (!job) return null
  const date = formatJalaliDate(job.created_at, ui.locale, {
    year: "numeric",
    month: "short",
    day: "numeric",
  })
  const time = formatTime(job.created_at, ui.locale)
  return `${date} · ${time}`
})

const badges = computed(() => {
  const items: Array<{ key: string; label: string; count: number }> = []
  const format = (value: number) => formatNumber(value, ui.locale)
  if (store.status.pending) {
    items.push({
      key: "pending",
      label: t("mediaRecovery.queued", { count: format(store.status.pending) }),
      count: store.status.pending,
    })
  }
  if (store.status.processing) {
    items.push({
      key: "processing",
      label: t("mediaRecovery.processing", { count: format(store.status.processing) }),
      count: store.status.processing,
    })
  }
  if (store.status.downloaded) {
    items.push({
      key: "downloaded",
      label: t("mediaRecovery.downloaded", { count: format(store.status.downloaded) }),
      count: store.status.downloaded,
    })
  }
  const failed = store.status.failed + store.status.unavailable
  if (failed) {
    items.push({
      key: "failed",
      label: t("mediaRecovery.failed", { count: format(failed) }),
      count: failed,
    })
  }
  if (store.status.retryable) {
    items.push({
      key: "retryable",
      label: t("mediaRecovery.retryable", { count: format(store.status.retryable) }),
      count: store.status.retryable,
    })
  }
  return items
})

async function fetchStatus() {
  try {
    await store.fetchStatus()
  } catch {
    // Errors are already stored in store.error by the store.
  }
}

onMounted(fetchStatus)
</script>

<template>
  <section class="sh-recovery" :aria-label="t('mediaRecovery.aria')">
    <div class="sh-recovery-head">
      <div class="sh-card-title">
        <Icon name="image" :size="15" />
        <span>{{ t("mediaRecovery.title") }}</span>
      </div>
      <span class="sh-badge">{{ formatNumber(store.status.total, ui.locale) }}</span>
    </div>

    <div v-if="badges.length" class="sh-recovery-badges">
      <span
        v-for="badge in badges"
        :key="badge.key"
        class="sh-badge"
        :class="`sh-badge--${badge.key}`"
      >
        {{ badge.label }}
      </span>
    </div>

    <p v-if="lastActivity" class="sh-recovery-meta">
      {{ t("mediaRecovery.lastActivity", { date: lastActivity }) }}
    </p>

    <p v-if="store.error" class="sh-recovery-error" role="alert">{{ store.error }}</p>

    <p v-if="store.loading" class="sh-recovery-meta" aria-busy="true">
      <span class="sh-pulse" aria-hidden="true">●</span>
      {{ t("mediaRecovery.updating") }}
    </p>
  </section>
</template>
