import { createI18n } from "vue-i18n"
import fa from "./messages/fa"
import en from "./messages/en"

export const SUPPORTED_LOCALES = ["fa", "en"] as const
export type AppLocale = (typeof SUPPORTED_LOCALES)[number]

export function dirForLocale(locale: AppLocale): "rtl" | "ltr" {
  return locale === "fa" ? "rtl" : "ltr"
}

export function localeFromDir(dir: string | null | undefined): AppLocale {
  return dir === "ltr" ? "en" : "fa"
}

export function detectInitialLocale(): AppLocale {
  if (typeof window === "undefined") return "fa"
  try {
    const stored = localStorage.getItem("tf-locale")
    if (stored === "fa" || stored === "en") return stored
    const legacyDir = localStorage.getItem("tf-dir")
    if (legacyDir === "ltr") return "en"
    if (legacyDir === "rtl") return "fa"
    if (document.documentElement.lang === "en") return "en"
  } catch {
    // Storage can be unavailable in restricted contexts.
  }
  return "fa"
}

export const i18n = createI18n({
  legacy: false,
  globalInjection: true,
  locale: detectInitialLocale(),
  fallbackLocale: "fa",
  messages: { fa, en },
})

export function setI18nLocale(locale: AppLocale) {
  i18n.global.locale.value = locale
}
