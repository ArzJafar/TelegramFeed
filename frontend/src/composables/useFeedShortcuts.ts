import { onUnmounted } from "vue"

interface Options<T> {
  items: T[]
  keyOf: (item: T) => string
  onRead: (item: T) => void
  onBookmark: (item: T) => void
  onOpen: (item: T) => void
}

const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches

export function useFeedShortcuts<T>(options: Options<T>) {
  let index = -1

  function cards(): HTMLElement[] {
    return Array.from(document.querySelectorAll<HTMLElement>("[data-feed-card]"))
  }

  function currentKey(): string | null {
    return cards()[index]?.dataset.feedKey ?? null
  }

  function apply(next: number) {
    const list = cards()
    if (!list.length) {
      index = -1
      return
    }
    const key = currentKey()
    if (key && !options.items.some((item) => options.keyOf(item) === key)) index = -1
    index = Math.max(0, Math.min(list.length - 1, next))
    list.forEach((card, i) => {
      if (i === index) card.setAttribute("data-focus", "true")
      else card.removeAttribute("data-focus")
    })
    list[index]?.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block: "center" })
    list[index]?.focus({ preventScroll: true })
  }

  function onKeydown(event: KeyboardEvent) {
    const target = event.target as HTMLElement | null
    if (target?.closest("input, textarea, select, [contenteditable='true']")) return
    if (target?.closest("dialog[open]")) return
    if (event.ctrlKey || event.metaKey || event.altKey) return

    const key = event.key.toLowerCase()
    if (key === "/") {
      event.preventDefault()
      document.querySelector<HTMLElement>(".search")?.click()
      return
    }
    if (key === "j" || key === "k") {
      event.preventDefault()
      apply(index < 0 ? 0 : index + (key === "j" ? 1 : -1))
      return
    }

    const active = options.items[index]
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
      index = -1
      cards().forEach((card) => card.removeAttribute("data-focus"))
    },
  }
}