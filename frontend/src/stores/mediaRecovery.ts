import { defineStore } from "pinia"
import { ref } from "vue"
import { api, type MediaBackfillStatus, type MediaBackfillJob } from "@/api/client"

export const useMediaRecoveryStore = defineStore("mediaRecovery", () => {
  const status = ref<MediaBackfillStatus>({
    total: 0,
    pending: 0,
    processing: 0,
    downloaded: 0,
    failed: 0,
    unavailable: 0,
    retry_scheduled: 0,
    retryable: 0,
  })
  const jobs = ref<MediaBackfillJob[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)

  async function fetchStatus() {
    loading.value = true
    error.value = null
    try {
      const [st, j] = await Promise.all([api.mediaBackfillStatus(), api.mediaBackfillJobs(20)])
      status.value = st
      jobs.value = j
    } catch (e) {
      error.value = e instanceof Error ? e.message : "Failed to load media recovery status"
    } finally {
      loading.value = false
    }
  }

  async function trigger() {
    loading.value = true
    error.value = null
    try {
      const res = await api.mediaBackfillTrigger()
      await fetchStatus()
      return res
    } catch (e) {
      error.value = e instanceof Error ? e.message : "Failed to start media recovery"
      throw e
    } finally {
      loading.value = false
    }
  }

  return {
    status,
    jobs,
    loading,
    error,
    fetchStatus,
    trigger,
  }
})
