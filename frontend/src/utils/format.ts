import type { AppLocale } from "@/i18n"

function detectLocale(explicit?: AppLocale): AppLocale {
  if (explicit) return explicit
  if (typeof document === "undefined") return "fa"
  const lang = document.documentElement.lang || ""
  if (lang.startsWith("en")) return "en"
  if (lang.startsWith("fa")) return "fa"
  return document.documentElement.dir === "ltr" ? "en" : "fa"
}

function numberLocale(locale: AppLocale): string {
  return locale === "fa" ? "fa-IR" : "en-US"
}

function dateLocale(locale: AppLocale, calendar: "auto" | "persian" = "auto"): string {
  if (locale === "fa") return "fa-IR-u-ca-persian"
  return calendar === "persian" ? "en-US-u-ca-persian" : "en-US"
}

function toDate(value: string | number | Date): Date | null {
  const date = value instanceof Date ? value : new Date(value)
  return Number.isNaN(date.getTime()) ? null : date
}

export function formatNumber(value: number, locale?: AppLocale): string {
  return new Intl.NumberFormat(numberLocale(detectLocale(locale))).format(value)
}

export interface DateFormatOptions {
  dateStyle?: "full" | "long" | "medium" | "short"
  timeStyle?: "full" | "long" | "medium" | "short"
  year?: "numeric" | "2-digit"
  month?: "numeric" | "2-digit" | "long" | "short" | "narrow"
  day?: "numeric" | "2-digit"
  weekday?: "long" | "short" | "narrow"
  hour?: "numeric" | "2-digit"
  minute?: "numeric" | "2-digit"
}

export function formatDate(
  value: string | number | Date,
  locale?: AppLocale,
  options: DateFormatOptions = { year: "numeric", month: "long", day: "numeric" },
): string {
  const date = toDate(value)
  if (!date) return ""
  const resolved = detectLocale(locale)
  const { dateStyle, timeStyle, ...parts } = options
  try {
    return new Intl.DateTimeFormat(dateLocale(resolved), {
      ...(dateStyle ? { dateStyle } : {}),
      ...(timeStyle ? { timeStyle } : {}),
      ...parts,
    }).format(date)
  } catch {
    return date.toLocaleString(numberLocale(resolved))
  }
}

/** Always uses the Persian (Jalali) calendar, even with Latin digits for English. */
export function formatJalaliDate(
  value: string | number | Date,
  locale?: AppLocale,
  options: DateFormatOptions = { year: "numeric", month: "long", day: "numeric" },
): string {
  const date = toDate(value)
  if (!date) return ""
  const resolved = detectLocale(locale)
  const { dateStyle, timeStyle, ...parts } = options
  try {
    return new Intl.DateTimeFormat(dateLocale(resolved, "persian"), {
      ...(dateStyle ? { dateStyle } : {}),
      ...(timeStyle ? { timeStyle } : {}),
      ...parts,
    }).format(date)
  } catch {
    return date.toLocaleDateString(numberLocale(resolved))
  }
}

export function formatTime(
  value: string | number | Date,
  locale?: AppLocale,
  options: DateFormatOptions = { hour: "2-digit", minute: "2-digit" },
): string {
  return formatDate(value, locale, options)
}

export function formatDateTime(
  value: string | number | Date,
  locale?: AppLocale,
): string {
  const date = toDate(value)
  if (!date) return ""
  const resolved = detectLocale(locale)
  try {
    return new Intl.DateTimeFormat(dateLocale(resolved), {
      year: "numeric",
      month: "long",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    }).format(date)
  } catch {
    return date.toLocaleString(numberLocale(resolved))
  }
}

export function formatRelative(iso: string, locale?: AppLocale): string {
  const date = toDate(iso)
  if (!date) return ""
  const resolved = detectLocale(locale)
  const rtl = resolved === "fa"
  const n = (v: number) => formatNumber(v, resolved)
  const diff = Date.now() - date.getTime()
  if (diff >= 0 && diff < 60_000) return rtl ? "اکنون" : "just now"
  if (diff >= 0 && diff < 3_600_000) {
    const mins = Math.floor(diff / 60_000)
    return rtl ? `${n(mins)} دقیقه پیش` : `${n(mins)}m ago`
  }
  if (diff >= 0 && diff < 86_400_000) {
    const hours = Math.floor(diff / 3_600_000)
    return rtl ? `${n(hours)} ساعت پیش` : `${n(hours)}h ago`
  }
  if (diff >= 0 && diff < 7 * 86_400_000) {
    const days = Math.floor(diff / 86_400_000)
    return rtl ? `${n(days)} روز پیش` : `${n(days)}d ago`
  }
  return formatDate(date, resolved)
}
