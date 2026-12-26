import { afterEach, describe, expect, it, vi } from "vitest"
import {
  formatJalaliDate,
  formatNumber,
  formatRelative,
  formatTime,
} from "./format"

afterEach(() => {
  vi.useRealTimers()
})

describe("format helpers", () => {
  it("shows the Jalali year in both locales with Latin digits for English", () => {
    const date = new Date("2026-12-26T12:00:00Z")
    const fa = formatJalaliDate(date, "fa")
    const en = formatJalaliDate(date, "en")
    expect(fa).toContain("۱۴۰۵")
    expect(en).toContain("1405")
    expect(fa).not.toBe(en)
  })

  it("formats numbers with locale digits", () => {
    expect(formatNumber(1234, "fa")).toMatch(/[۰-۹]/)
    expect(formatNumber(1234, "en")).toBe("1,234")
  })

  it("formats relative time in both locales", () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date("2026-12-26T12:00:00Z"))
    const iso = new Date("2026-12-26T10:00:00Z").toISOString()
    expect(formatRelative(iso, "en")).toBe("2h ago")
    expect(formatRelative(iso, "fa")).toContain("۲")
    expect(formatRelative(iso, "fa")).toContain("ساعت")
  })

  it("formats time", () => {
    const date = new Date("2026-12-26T12:30:00Z")
    expect(formatTime(date, "en")).toMatch(/\d/)
  })
})
