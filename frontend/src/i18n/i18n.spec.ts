import { describe, expect, it } from "vitest"
import { createI18n } from "vue-i18n"
import fa from "./messages/fa"
import en from "./messages/en"

function flatten(obj: Record<string, unknown>, prefix = ""): Record<string, string> {
  const out: Record<string, string> = {}
  for (const [key, value] of Object.entries(obj)) {
    const path = prefix ? `${prefix}.${key}` : key
    if (value && typeof value === "object") {
      Object.assign(out, flatten(value as Record<string, unknown>, path))
    } else {
      out[path] = String(value)
    }
  }
  return out
}

describe("i18n messages", () => {
  const faFlat = flatten(fa)
  const enFlat = flatten(en)

  it("has identical keys in Persian and English", () => {
    expect(Object.keys(faFlat).sort()).toEqual(Object.keys(enFlat).sort())
  })

  it("has non-empty values for every key", () => {
    for (const [key, value] of Object.entries({ ...faFlat, ...enFlat })) {
      expect(value.trim(), key).not.toBe("")
    }
  })

  it("keeps interpolation placeholders consistent", () => {
    const placeholders = (s: string) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort()
    for (const key of Object.keys(faFlat)) {
      expect(placeholders(faFlat[key]), key).toEqual(placeholders(enFlat[key]))
    }
  })

  it("compiles every message in both locales", () => {
    for (const locale of ["fa", "en"] as const) {
      const i18n = createI18n({ legacy: false, locale, messages: { fa, en } })
      for (const key of Object.keys(faFlat)) {
        expect(() => i18n.global.t(key), `${locale}:${key}`).not.toThrow()
      }
    }
  })
})
