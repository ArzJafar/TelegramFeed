/**
 * Derive reading structure from Telegram message HTML.
 *
 * Telegram posts have no structured title. We only treat the first line as a
 * title when the source HTML itself marks it as a headline (heading tag or
 * bold/strong covering the main part of the line, reasonably short). Otherwise
 * the title is null and the reader shows the message without inventing one.
 */

export interface PostContentLine {
  html: string
  text: string
  hasHeading: boolean
  hasStrong: boolean
  strongLength: number
}

export interface PostBlock {
  html: string
  text: string
}

export interface DerivedPostContent {
  title: string | null
  dek: string | null
  body: PostBlock[]
  previewText: string | null
  hasText: boolean
}

const MAX_TITLE_CHARS = 120
const MAX_DEK_CHARS = 240
const MAX_PREVIEW_CHARS = 150

const BLOCK_TAGS = new Set([
  "P",
  "DIV",
  "BLOCKQUOTE",
  "PRE",
  "UL",
  "OL",
  "H1",
  "H2",
  "H3",
  "H4",
  "H5",
  "H6",
  "HR",
  "TABLE",
  "SECTION",
  "ARTICLE",
  "HEADER",
  "FOOTER",
])

function charLength(value: string): number {
  return [...value].length
}

export function normalizePostText(value: string): string {
  return value.replace(/\u00a0/g, " ").replace(/\s+/g, " ").trim()
}

function appendTextWithBreaks(
  parent: Element,
  text: string,
  doc: Document,
  flush: () => void,
): void {
  const parts = text.split(/\r?\n/)
  parts.forEach((part, index) => {
    if (index > 0) flush()
    if (part) parent.appendChild(doc.createTextNode(part))
  })
}

function lineFromElement(
  el: Element,
  html: string,
  doc: Document,
  hasHeading: boolean,
): PostContentLine {
  const text = normalizePostText(el.textContent || "")
  const strongEls = Array.from(el.querySelectorAll("b, strong"))
  const strongText = strongEls.map((node) => normalizePostText(node.textContent || "")).join(" ")
  return {
    html,
    text,
    hasHeading,
    hasStrong: hasHeading || strongEls.length > 0,
    strongLength: charLength(strongText),
  }
}

export function extractPostLines(raw: string | null | undefined): PostContentLine[] {
  if (!raw || !raw.trim()) return []
  if (typeof DOMParser === "undefined") {
    const text = normalizePostText(raw.replace(/<[^>]*>/g, " "))
    return text ? [{ html: raw, text, hasHeading: false, hasStrong: false, strongLength: 0 }] : []
  }

  let doc: Document
  try {
    doc = new DOMParser().parseFromString("<body>" + raw + "</body>", "text/html")
  } catch {
    const text = normalizePostText(raw.replace(/<[^>]*>/g, " "))
    return text ? [{ html: raw, text, hasHeading: false, hasStrong: false, strongLength: 0 }] : []
  }

  const lines: PostContentLine[] = []
  let buffer = doc.createElement("div")

  const flush = () => {
    const text = normalizePostText(buffer.textContent || "")
    if (text) {
      lines.push(lineFromElement(buffer, buffer.innerHTML.trim(), doc, false))
    }
    buffer = doc.createElement("div")
  }

  const appendNode = (node: Node) => {
    if (node.nodeType === Node.TEXT_NODE) {
      appendTextWithBreaks(buffer, node.textContent || "", doc, flush)
      return
    }
    if (node.nodeType !== Node.ELEMENT_NODE) return
    const el = node as Element
    const tag = el.tagName.toUpperCase()
    if (tag === "BR") {
      flush()
      return
    }
    if (BLOCK_TAGS.has(tag)) {
      flush()
      const text = normalizePostText(el.textContent || "")
      if (!text) return
      const isHeading = /^H[1-6]$/.test(tag)
      const inner = tag === "P" || tag === "DIV" ? el.innerHTML : el.outerHTML
      lines.push(lineFromElement(el, inner.trim(), doc, isHeading))
      return
    }
    buffer.appendChild(el.cloneNode(true))
  }

  for (const child of Array.from(doc.body.childNodes)) appendNode(child)
  flush()
  return lines
}

function isHeadline(line: PostContentLine): boolean {
  const length = charLength(line.text)
  if (length < 2 || length > MAX_TITLE_CHARS) return false
  if (line.hasHeading) return true
  if (!line.hasStrong) return false
  // Bold must cover the main part of the line, not one word inside a paragraph.
  const threshold = Math.max(2, Math.ceil(length * 0.6))
  return line.strongLength >= threshold
}

function truncateText(value: string, max: number): string {
  const chars = [...value]
  if (chars.length <= max) return value
  const slice = chars.slice(0, max).join("")
  const lastSpace = slice.lastIndexOf(" ")
  const cut = lastSpace > max * 0.6 ? slice.slice(0, lastSpace) : slice
  return cut.trimEnd() + "…"
}

export function derivePostContent(raw: string | null | undefined): DerivedPostContent {
  const lines = extractPostLines(raw)
  if (!lines.length) {
    return { title: null, dek: null, body: [], previewText: null, hasText: false }
  }

  const first = lines[0]
  const takeTitle = isHeadline(first)
  const title = takeTitle ? first.text : null
  const bodyLines = takeTitle ? lines.slice(1) : lines
  const body = bodyLines.map((line) => ({ html: line.html, text: line.text }))

  const previewSource = bodyLines[0]?.text ?? null
  const previewText = previewSource ? truncateText(previewSource, MAX_PREVIEW_CHARS) : null
  const dek = title && previewSource ? truncateText(previewSource, MAX_DEK_CHARS) : null

  return {
    title,
    dek,
    body,
    previewText,
    hasText: true,
  }
}
