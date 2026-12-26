import { beforeEach, afterEach, describe, expect, it, vi } from "vitest"
import { createPinia, setActivePinia } from "pinia"
import { useUiStore } from "./ui"

function resetRoot() {
  const root = document.documentElement
  root.removeAttribute("data-style")
  root.removeAttribute("data-theme")
  root.removeAttribute("data-theme-mode")
  root.removeAttribute("data-reader-font")
  root.removeAttribute("data-reader-size")
  root.lang = "fa"
  root.dir = "rtl"
}

beforeEach(() => {
  localStorage.clear()
  resetRoot()
  setActivePinia(createPinia())
})

afterEach(() => {
  vi.restoreAllMocks()
  delete (window as unknown as { matchMedia?: unknown }).matchMedia
})

describe("ui store", () => {
  it("defaults to style A, system theme and Persian RTL", () => {
    const ui = useUiStore()
    expect(ui.style).toBe("a")
    expect(ui.themeMode).toBe("system")
    expect(ui.locale).toBe("fa")
    expect(ui.dir).toBe("rtl")
    expect(ui.readerFont).toBe("naskh")
    expect(ui.readerSize).toBe("md")
    expect(document.documentElement.dataset.style).toBe("a")
  })

  it("persists style, theme, locale and reader typography", () => {
    const ui = useUiStore()
    ui.setStyle("b")
    ui.setThemeMode("dark")
    ui.setLocale("en")
    ui.setReaderFont("vazirmatn")
    ui.setReaderSize("xl")

    expect(localStorage.getItem("tf-style")).toBe("b")
    expect(localStorage.getItem("tf-theme")).toBe("dark")
    expect(localStorage.getItem("tf-locale")).toBe("en")
    expect(localStorage.getItem("tf-dir")).toBe("ltr")
    expect(localStorage.getItem("tf-reader-font")).toBe("vazirmatn")
    expect(localStorage.getItem("tf-reader-size")).toBe("xl")

    const root = document.documentElement
    expect(root.dataset.style).toBe("b")
    expect(root.dataset.theme).toBe("dark")
    expect(root.lang).toBe("en")
    expect(root.dir).toBe("ltr")
    expect(root.dataset.readerFont).toBe("vazirmatn")
    expect(root.dataset.readerSize).toBe("xl")
  })

  it("restores saved preferences and legacy tf-dir", () => {
    localStorage.setItem("tf-style", "b")
    localStorage.setItem("tf-theme", "light")
    localStorage.setItem("tf-dir", "ltr")
    localStorage.setItem("tf-reader-font", "estedad")
    localStorage.setItem("tf-reader-size", "lg")

    const ui = useUiStore()
    expect(ui.style).toBe("b")
    expect(ui.themeMode).toBe("light")
    expect(ui.locale).toBe("en")
    expect(ui.readerFont).toBe("estedad")
    expect(ui.readerSize).toBe("lg")
  })

  it("resolves system theme and reacts to preference changes", () => {
    const listeners: Array<(event: MediaQueryListEvent) => void> = []
    const mql = {
      matches: false,
      addEventListener: (_: string, cb: (event: MediaQueryListEvent) => void) => {
        listeners.push(cb)
      },
      removeEventListener: vi.fn(),
    }
    ;(window as unknown as { matchMedia: unknown }).matchMedia = vi.fn(() => mql)
    setActivePinia(createPinia())

    const ui = useUiStore()
    expect(ui.resolvedTheme).toBe("light")
    expect(document.documentElement.dataset.theme).toBe("")

    listeners[0]?.({ matches: true } as MediaQueryListEvent)
    return Promise.resolve().then(() => {
      expect(ui.resolvedTheme).toBe("dark")
      expect(document.documentElement.dataset.theme).toBe("dark")
    })
  })

  it("supports legacy toggle helpers", () => {
    const ui = useUiStore()
    ui.toggleTheme()
    expect(ui.themeMode).toBe("dark")
    ui.toggleTheme()
    expect(ui.themeMode).toBe("light")
    ui.toggleDir()
    expect(ui.locale).toBe("en")
    expect(ui.dir).toBe("ltr")
  })
})
