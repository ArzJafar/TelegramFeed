export function syncStatusKey(status: string | null | undefined): string | null {
  switch (status) {
    case "ok":
      return "sync.statusOk"
    case "failed":
      return "sync.statusFailed"
    case "pending":
      return "sync.statusPending"
    case "running":
      return "sync.statusRunning"
    case "rate_limited":
      return "sync.statusRateLimited"
    case "error":
      return "sync.statusError"
    default:
      return null
  }
}

export function syncModeKey(mode: string | null | undefined): string | null {
  switch (mode) {
    case "manual":
      return "sync.modeManual"
    case "auto":
      return "sync.modeAuto"
    case "reconcile":
      return "sync.modeReconcile"
    case "media_backfill":
      return "sync.modeMedia"
    default:
      return null
  }
}
