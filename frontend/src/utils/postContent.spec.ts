import { describe, expect, it } from "vitest"
import { derivePostContent, extractPostLines } from "./postContent"

describe("derivePostContent", () => {
  it("keeps a single plain line as body without a title", () => {
    const d = derivePostContent("سلام دنیا")
    expect(d.title).toBeNull()
    expect(d.body.map((b) => b.text)).toEqual(["سلام دنیا"])
    expect(d.previewText).toBe("سلام دنیا")
    expect(d.dek).toBeNull()
    expect(d.hasText).toBe(true)
  })

  it("does not fabricate a title from a long paragraph", () => {
    const paragraph = "این یک پاراگراف بلند است که هیچ تیتری ندارد و ".repeat(6).trim()
    const d = derivePostContent(`<p>${paragraph}</p>`)
    expect(d.title).toBeNull()
    expect(d.body[0].text).toBe(paragraph)
    expect(d.previewText?.endsWith("…")).toBe(true)
    expect([...(d.previewText ?? "")].length).toBeLessThanOrEqual(151)
    expect(d.dek).toBeNull()
  })

  it("uses a heading tag as a title and removes it from the body", () => {
    const d = derivePostContent("<h2>تیتر خبر</h2><p>متن خبر</p>")
    expect(d.title).toBe("تیتر خبر")
    expect(d.body.map((b) => b.text)).toEqual(["متن خبر"])
    expect(d.body.some((b) => b.text.includes("تیتر خبر"))).toBe(false)
    expect(d.previewText).toBe("متن خبر")
  })

  it("uses a fully bold short first line as a title", () => {
    const d = derivePostContent("<p><b>Release notes</b></p><p>Version 2 is available.</p>")
    expect(d.title).toBe("Release notes")
    expect(d.body.map((b) => b.text)).toEqual(["Version 2 is available."])
  })

  it("rejects a short bold fragment inside a normal line", () => {
    const d = derivePostContent("<p>This <b>is</b> a paragraph with only one bold word.</p>")
    expect(d.title).toBeNull()
    expect(d.body[0].text).toContain("This")
    expect(d.body[0].html).toContain("<b>is</b>")
  })

  it("rejects an overlong bold line as a title", () => {
    const line = "A".repeat(140)
    const d = derivePostContent(`<p><b>${line}</b></p><p>Body</p>`)
    expect(d.title).toBeNull()
    expect(d.body[0].text).toBe(line)
  })

  it("keeps image-only and album posts free of fabricated text", () => {
    expect(derivePostContent("")).toMatchObject({
      title: null,
      dek: null,
      body: [],
      previewText: null,
      hasText: false,
    })
    expect(derivePostContent('<p><img src="x.png"></p>')).toMatchObject({
      title: null,
      body: [],
      hasText: false,
    })
  })

  it("keeps link posts as body content with no invented title", () => {
    const d = derivePostContent('<p><a href="https://example.com/post">Read the story</a></p>')
    expect(d.title).toBeNull()
    expect(d.body[0].text).toBe("Read the story")
    expect(d.body[0].html).toContain('href="https://example.com/post"')
  })

  it("handles English content with the same rules", () => {
    const withTitle = derivePostContent("<p><strong>Kernel update</strong></p><p>Details inside.</p>")
    expect(withTitle.title).toBe("Kernel update")
    expect(withTitle.body).toHaveLength(1)

    const plain = derivePostContent("Just an English sentence with no headline.")
    expect(plain.title).toBeNull()
    expect(plain.body[0].text).toBe("Just an English sentence with no headline.")
  })

  it("splits lines on br and newlines", () => {
    const lines = extractPostLines("First line<br>Second line")
    expect(lines.map((l) => l.text)).toEqual(["First line", "Second line"])
  })
})
