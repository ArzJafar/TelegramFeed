<script setup lang="ts">
import { ref, watchEffect } from "vue"

const props = defineProps<{
  content?: string | null
  dir?: "ltr" | "rtl" | "auto"
}>() as {
  content?: string | null
  dir?: "ltr" | "rtl" | "auto"
}

const emit = defineEmits<{
  (e: "link", url: string): void
}>()

const html = ref("")

// Allow-list of safe HTML elements Telegram messages may contain.
const ALLOWED_TAGS = new Set([
  "p", "br", "b", "strong", "i", "em", "u", "s", "del", "a", "code", "pre",
  "blockquote", "ul", "ol", "li", "h1", "h2", "h3", "h4", "h5", "h6", "hr",
])
const DROP_CONTENT_TAGS = new Set([
  "script", "style", "iframe", "object", "embed", "svg", "math", "template", "noscript",
])

const ALLOWED_ATTRS = new Set(["href", "title", "rel", "target"])

function sanitize(raw: string): string {
  if (!raw) return ""
  let doc: Document
  try {
    doc = new DOMParser().parseFromString(raw, "text/html")
  } catch {
    return escapeHtml(raw)
  }
  const walker = document.createTreeWalker(doc.body, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT)
  const nodesToRemove: Node[] = []
  const nodesToUnwrap: Node[] = []
  let node: Node | null = walker.nextNode()
  while (node) {
    if (node.nodeType === Node.ELEMENT_NODE) {
      const el = node as Element
      const tag = el.tagName.toLowerCase()
      if (DROP_CONTENT_TAGS.has(tag)) {
        nodesToRemove.push(el)
      } else if (!ALLOWED_TAGS.has(tag)) {
        // Unwrap unknown inline elements (e.g. <span>, <tg-spoiler>) so their text survives.
        nodesToUnwrap.push(el)
      } else {
        // Strip disallowed attributes.
        for (const attr of Array.from(el.attributes)) {
          if (!ALLOWED_ATTRS.has(attr.name)) {
            el.removeAttribute(attr.name)
          }
        }
        // Harden links.
        if (tag === "a") {
          const href = el.getAttribute("href")
          if (!href || !/^https?:\/\//i.test(href)) {
            el.removeAttribute("href")
          } else {
            el.setAttribute("target", "_blank")
            el.setAttribute("rel", "noopener noreferrer")
            const onLinkClick = (ev: Event) => {
              const h = el.getAttribute("href")
              if (h) {
                ev.preventDefault()
                emit("link", h)
              }
            }
            el.addEventListener("click", onLinkClick)
          }
        }
      }
    }
    node = walker.nextNode()
  }
  for (const n of nodesToUnwrap) {
    const parent = n.parentNode
    if (!parent) continue
    while (n.firstChild) {
      parent.insertBefore(n.firstChild, n)
    }
    parent.removeChild(n)
  }
  for (const n of nodesToRemove) {
    n.parentNode?.removeChild(n)
  }
  return doc.body.innerHTML
}

function escapeHtml(raw: string): string {
  return raw
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;")
    .replace(/\n/g, "<br>")
}

watchEffect(() => {
  html.value = props.content ? sanitize(props.content) : ""
})
</script>

<template>
  <div
    class="tf-read break-words text-sm text-surface-200"
    :dir="dir ?? 'auto'"
    v-html="html"
  />
</template>
