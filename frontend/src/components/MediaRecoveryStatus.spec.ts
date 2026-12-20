import { describe, it, expect, vi } from "vitest"
import { mount } from "@vue/test-utils"
import MediaRecoveryStatus from "./MediaRecoveryStatus.vue"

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

describe("MediaRecoveryStatus", () => {
  it("renders total and state badges", () => {
    const w = mount(MediaRecoveryStatus)
    expect(w.text()).toContain("بازیابی رسانه")
    expect(w.text()).toContain("5")
    expect(w.text()).toContain("در صف")
    expect(w.text()).toContain("در حال پردازش")
    expect(w.text()).toContain("تغییر یافت")
    expect(w.text()).toContain("ناموفق")
    expect(w.text()).toContain("قابل تلاش دوباره")
  })

  it("shows last activity when a job exists", () => {
    const w = mount(MediaRecoveryStatus)
    expect(w.text()).toContain("آخرین فعالیت:")
  })

  it("shows loading state when store is loading", async () => {
    mockStore.loading = true
    const w = mount(MediaRecoveryStatus)
    await w.vm.$nextTick()
    expect(w.text()).toContain("در حال به‌روزرسانی…")
  })

  it("shows error when present", async () => {
    mockStore.error = "خطا در اتصال"
    const w = mount(MediaRecoveryStatus)
    await w.vm.$nextTick()
    expect(w.text()).toContain("خطا در اتصال")
  })
})
