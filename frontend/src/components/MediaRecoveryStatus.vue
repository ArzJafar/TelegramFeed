<script setup lang="ts">
import { onMounted, computed } from "vue"
import { useMediaRecoveryStore } from "@/stores/mediaRecovery"
import Badge from "@/components/ui/Badge.vue"
import Card from "@/components/ui/Card.vue"
import Icon from "@/components/Icon.vue"

const store = useMediaRecoveryStore()

const lastActivity = computed(() => {
  const job = store.jobs[0]
  return job ? new Date(job.created_at).toLocaleString() : null
})

async function fetch() {
  try {
    await store.fetchStatus()
  } catch (e) {
    // Errors are already stored in store.error by the store.
  }
}

onMounted(fetch)
</script>

<template>
  <Card padding="sm" bordered class="recovery-card" aria-label="بازیابی رسانه تاریخی">
    <div class="flex items-center justify-between gap-3">
      <div class="flex items-center gap-2 text-xs font-medium text-surface-200">
        <Icon name="image" :size="14" /> <span>بازیابی رسانه</span>
      </div>
      <Badge :variant="store.status.total ? 'info' : 'default'" size="sm">
        {{ store.status.total }}
      </Badge>
    </div>

    <div class="mt-2 flex flex-wrap gap-1.5">
      <Badge
        v-if="store.status.pending"
        variant="warning"
        size="sm"
        :title="`${store.status.pending} watched`"
      >
        {{ store.status.pending }} در صف
      </Badge>
      <Badge
        v-if="store.status.processing"
        variant="warning"
        size="sm"
        :title="`${store.status.processing} downloading`"
      >
        {{ store.status.processing }} در حال پردازش
      </Badge>
      <Badge v-if="store.status.downloaded" variant="success" size="sm">
        {{ store.status.downloaded }} تغییر یافت
      </Badge>
      <Badge
        v-if="store.status.failed || store.status.unavailable"
        variant="error"
        size="sm"
        :title="`${store.status.failed + store.status.unavailable} ناموفق`"
      >
        {{ store.status.failed + store.status.unavailable }} ناموفق
      </Badge>
      <Badge v-if="store.status.retryable" variant="warning" size="sm">
        {{ store.status.retryable }} قابل تلاش دوباره
      </Badge>
    </div>

    <div v-if="lastActivity" class="mt-2 text-xs text-surface-500">
      آخرین فعالیت: {{ lastActivity }}
    </div>

    <div v-if="store.error" class="mt-2 text-xs text-red-400">{{ store.error }}</div>

    <div
      v-if="store.loading"
      class="mt-2 text-xs text-surface-400 flex items-center gap-1.5"
      aria-busy="true"
    >
      <span class="animate-pulse" aria-hidden="true">●</span>
      در حال به‌روزرسانی…
    </div>
  </Card>
</template>

<style scoped>
.recovery-card {
  direction: inherit;
}
</style>
