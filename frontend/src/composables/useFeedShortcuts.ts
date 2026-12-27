import { onUnmounted } from "vue"

interface Options<T> {
  items: () => T[]
  keyOf: (item: T) => string
  onRead: (item: T) => void
  onBookmark: (item: T) => void
  onOpen: (item: T) => void
  onFocus?: (item: T) => void
}

const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches

export function useFeedShortcuts<T>(options: Options<T>) {
  function cards(): HTMLElement[] {
    return Array.from(document.querySelectorAll<HTMLElement>("[data-feed-card]"))
  }

  function currentKey(): string | null {
    return document.querySelector<HTMLElement>("[data-feed-card][data-focus='true']")?.dataset.feedKey ?? null
  }

  function activeItem(): T | null {
    const key = currentKey()
    if (!key) return null
    return options.items().find((item) => options.keyOf(item) === key) ?? null
  }

  function move(delta: number) {
    const list = cards()
    if (!list.length) return
    const current = currentKey()
    let index = current ? list.findIndex((card) => card.dataset.feedKey === current) : -1
    if (index < 0) index = delta > 0 ? -1 : 0
    const next = Math.max(0, Math.min(list.length - 1, index + delta))
    list.forEach((card, i) => {
      if (i === next) card.setAttribute("data-focus", "true")
      else card.removeAttribute("data-focus")
    })
    list[next]?.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block: "center" })
    list[next]?.focus({ preventScroll: true })
    const key = list[next]?.dataset.feedKey
    const item = options.items().find((candidate) => options.keyOf(candidate) === key)
    if (item) options.onFocus?.(item)
  }

  function onKeydown(event: KeyboardEvent) {
    const target = event.target as HTMLElement | null
    if (target?.closest("input, textarea, select, [contenteditable='true']")) return
    if (target?.closest("dialog[open]")) return
    if (event.ctrlKey || event.metaKey || event.altKey) return

    const key = event.key.toLowerCase()
    if (key === "/") {
      event.preventDefault()
      const searches = Array.from(document.querySelectorAll<HTMLElement>(".search"))
      const target =
        searches.find((el) => {
          const rect = el.getBoundingClientRect()
          const style = window.getComputedStyle(el)
          return (
            rect.width > 0 &&
            rect.height > 0 &&
            style.visibility !== "hidden" &&
            style.display !== "none"
          )
        }) ?? searches[0]
      target?.click()
      return
    }
    if (key === "j" || key === "k") {
      event.preventDefault()
      move(key === "j" ? 1 : -1)
      return
    }

    const active = activeItem()
    if (!active) return
    if (key === "e") {
      event.preventDefault()
      options.onRead(active)
    } else if (key === "b") {
      event.preventDefault()
      options.onBookmark(active)
    } else if (key === "o") {
      event.preventDefault()
      options.onOpen(active)
    }
  }

  document.addEventListener("keydown", onKeydown)
  onUnmounted(() => document.removeEventListener("keydown", onKeydown))

  return {
    reset() {
      cards().forEach((card) => card.removeAttribute("data-focus"))
    },
  }
}
