import { defineStore } from "pinia"
import { computed, ref, watch } from "vue"
import { detectInitialLocale, dirForLocale, setI18nLocale, type AppLocale } from "@/i18n"

export type AppStyle = "a" | "b"
export type ThemeMode = "light" | "dark" | "system"
export type ReaderFont = "naskh" | "estedad" | "vazirmatn"
export type ReaderSize = "sm" | "md" | "lg" | "xl"

function readStorage(key: string): string | null {
  try {
    return localStorage.getItem(key)
  } catch {
    return null
  }
}

function writeStorage(key: string, value: string): void {
  try {
    localStorage.setItem(key, value)
  } catch {
    // Storage can be unavailable (private mode / restricted webviews).
  }
}

function initialStyle(): AppStyle {
  return readStorage("tf-style") === "b" ? "b" : "a"
}

function initialThemeMode(): ThemeMode {
  const stored = readStorage("tf-theme")
  if (stored === "light" || stored === "dark" || stored === "system") return stored
  return "system"
}

function initialReaderFont(): ReaderFont {
  const stored = readStorage("tf-reader-font")
  if (stored === "estedad" || stored === "vazirmatn" || stored === "naskh") return stored
  return "naskh"
}

function initialReaderSize(): ReaderSize {
  const stored = readStorage("tf-reader-size")
  if (stored === "sm" || stored === "md" || stored === "lg" || stored === "xl") return stored
  return "md"
}

function systemPrefersDark(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") return false
  try {
    return window.matchMedia("(prefers-color-scheme: dark)").matches
  } catch {
    return false
  }
}

export const useUiStore = defineStore("ui", () => {
  const style = ref<AppStyle>(initialStyle())
  const themeMode = ref<ThemeMode>(initialThemeMode())
  const systemDark = ref(systemPrefersDark())
  const locale = ref<AppLocale>(detectInitialLocale())
  const readerFont = ref<ReaderFont>(initialReaderFont())
  const readerSize = ref<ReaderSize>(initialReaderSize())
  const paletteOpen = ref(false)

  const dir = computed<"rtl" | "ltr">(() => dirForLocale(locale.value))
  const resolvedTheme = computed<"light" | "dark">(() =>
    themeMode.value === "system" ? (systemDark.value ? "dark" : "light") : themeMode.value,
  )
  // Compatibility alias for older callers expecting a resolved theme.
  const theme = computed<"light" | "dark">(() => resolvedTheme.value)

  function applyRootAttributes() {
    if (typeof document === "undefined") return
    const root = document.documentElement
    root.dataset.style = style.value
    root.dataset.theme = resolvedTheme.value === "dark" ? "dark" : ""
    root.dataset.themeMode = themeMode.value
    root.lang = locale.value
    root.dir = dir.value
    root.dataset.readerFont = readerFont.value
    root.dataset.readerSize = readerSize.value
  }

  function setStyle(next: AppStyle) {
    style.value = next === "b" ? "b" : "a"
    writeStorage("tf-style", style.value)
    applyRootAttributes()
  }

  function setThemeMode(next: ThemeMode) {
    themeMode.value = next
    writeStorage("tf-theme", themeMode.value)
    applyRootAttributes()
  }

  function setLocale(next: AppLocale) {
    const value: AppLocale = next === "en" ? "en" : "fa"
    locale.value = value
    setI18nLocale(value)
    writeStorage("tf-locale", value)
    // Keep the previous key in sync for existing scripts and older builds.
    writeStorage("tf-dir", value === "fa" ? "rtl" : "ltr")
    applyRootAttributes()
  }

  function setReaderFont(next: ReaderFont) {
    readerFont.value =
      next === "estedad" || next === "vazirmatn" || next === "naskh" ? next : "naskh"
    writeStorage("tf-reader-font", readerFont.value)
    applyRootAttributes()
  }

  function setReaderSize(next: ReaderSize) {
    readerSize.value = next === "sm" || next === "lg" || next === "xl" ? next : "md"
    writeStorage("tf-reader-size", readerSize.value)
    applyRootAttributes()
  }

  function toggleTheme() {
    setThemeMode(resolvedTheme.value === "dark" ? "light" : "dark")
  }

  function toggleDir() {
    setLocale(locale.value === "fa" ? "en" : "fa")
  }

  function openPalette() {
    paletteOpen.value = true
  }

  function closePalette() {
    paletteOpen.value = false
  }

  applyRootAttributes()

  if (typeof window !== "undefined" && typeof window.matchMedia === "function") {
    try {
      const media = window.matchMedia("(prefers-color-scheme: dark)")
      const onChange = (event: MediaQueryListEvent) => {
        systemDark.value = event.matches
      }
      if (typeof media.addEventListener === "function") {
        media.addEventListener("change", onChange)
      } else if (typeof media.addListener === "function") {
        media.addListener(onChange)
      }
    } catch {
      // Ignore environments with partial matchMedia implementations.
    }
  }

  watch(systemDark, () => {
    if (themeMode.value === "system") applyRootAttributes()
  })

  return {
    style,
    theme,
    themeMode,
    resolvedTheme,
    locale,
    dir,
    readerFont,
    readerSize,
    paletteOpen,
    setStyle,
    setThemeMode,
    setLocale,
    setReaderFont,
    setReaderSize,
    toggleTheme,
    toggleDir,
    openPalette,
    closePalette,
  }
})
