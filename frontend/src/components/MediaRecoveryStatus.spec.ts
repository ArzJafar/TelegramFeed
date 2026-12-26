import { describe, it, expect, vi } from "vitest"
import { mount } from "@vue/test-utils"
import { createI18n } from "vue-i18n"
import { createPinia } from "pinia"
import MediaRecoveryStatus from "./MediaRecoveryStatus.vue"
import fa from "@/i18n/messages/fa"

const mockStore: {
  status: {
    total: number
    pending: number
    processing: number
    downloaded: number
    failed: number
    unavailable: number
    retry_scheduled: number
    retryable: number
  }
  jobs: { created_at: string }[]
  loading: boolean
  error: string | null
  fetchStatus: ReturnType<typeof vi.fn>
  trigger: ReturnType<typeof vi.fn>
} = {
  status: {
    total: 5,
    pending: 2,
    processing: 1,
    downloaded: 2,
    failed: 1,
    unavailable: 0,
    retry_scheduled: 0,
    retryable: 1,
  },
  jobs: [{ created_at: new Date().toISOString() }],
  loading: false,
  error: null,
  fetchStatus: vi.fn(),
  trigger: vi.fn(),
}

vi.mock("@/stores/mediaRecovery", () => ({
  useMediaRecoveryStore: () => mockStore,
}))

function mountStatus() {
  return mount(MediaRecoveryStatus, {
    global: {
      plugins: [createPinia(), createI18n({ legacy: false, locale: "fa", messages: { fa } })],
    },
  })
}

describe("MediaRecoveryStatus", () => {
  it("renders total and state badges", () => {
    const w = mountStatus()
    expect(w.text()).toContain("بازیابی رسانه")
    expect(w.text()).toContain("۵")
    expect(w.text()).toContain("در صف")
    expect(w.text()).toContain("در حال پردازش")
    expect(w.text()).toContain("دریافت‌شده")
    expect(w.text()).toContain("ناموفق")
    expect(w.text()).toContain("قابل تلاش دوباره")
  })

  it("shows last activity when a job exists", () => {
    const w = mountStatus()
    expect(w.text()).toContain("آخرین فعالیت:")
  })

  it("shows loading state when store is loading", async () => {
    mockStore.loading = true
    const w = mountStatus()
    await w.vm.$nextTick()
    expect(w.text()).toContain("در حال به‌روزرسانی…")
  })

  it("shows error when present", async () => {
    mockStore.error = "خطا در اتصال"
    const w = mountStatus()
    await w.vm.$nextTick()
    expect(w.text()).toContain("خطا در اتصال")
  })
})
