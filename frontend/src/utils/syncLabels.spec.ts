import { describe, expect, it } from "vitest"
import { syncModeKey, syncStatusKey } from "./syncLabels"

describe("sync labels", () => {
  it("maps known channel/job statuses", () => {
    expect(syncStatusKey("ok")).toBe("sync.statusOk")
    expect(syncStatusKey("rate_limited")).toBe("sync.statusRateLimited")
    expect(syncStatusKey("failed")).toBe("sync.statusFailed")
    expect(syncStatusKey("running")).toBe("sync.statusRunning")
    expect(syncStatusKey("pending")).toBe("sync.statusPending")
    expect(syncStatusKey("error")).toBe("sync.statusError")
  })

  it("falls back to null for unknown or empty statuses", () => {
    expect(syncStatusKey(null)).toBeNull()
    expect(syncStatusKey("")).toBeNull()
    expect(syncStatusKey("something_else")).toBeNull()
  })

  it("maps known sync job modes", () => {
    expect(syncModeKey("manual")).toBe("sync.modeManual")
    expect(syncModeKey("auto")).toBe("sync.modeAuto")
    expect(syncModeKey("reconcile")).toBe("sync.modeReconcile")
    expect(syncModeKey("media_backfill")).toBe("sync.modeMedia")
    expect(syncModeKey("custom")).toBeNull()
  })
})
