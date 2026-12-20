import { describe, it, expect } from "vitest"
import { mount } from "@vue/test-utils"
import MediaLightbox from "./MediaLightbox.vue"

const items = [
  { src: "/media/a", alt: "image a", title: "A" },
  { src: "/media/b", alt: "image b", title: "B" },
]

function dispatchKey(key: string) {
  document.dispatchEvent(new KeyboardEvent("keydown", { key }))
}

describe("MediaLightbox", () => {
  it("is hidden when open is false", () => {
    const w = mount(MediaLightbox, { props: { open: false, items, index: 0 } })
    expect(w.html()).not.toContain("Media preview")
  })

  it("renders the current image and counter", () => {
    const w = mount(MediaLightbox, { props: { open: true, items, index: 1 } })
    expect(w.find("img").attributes("src")).toBe("/media/b")
    expect(w.text()).toContain("2 / 2")
  })

  it("emits close on Escape key", () => {
    const w = mount(MediaLightbox, { props: { open: true, items, index: 0 } })
    dispatchKey("Escape")
    expect(w.emitted("update:open")).toBeTruthy()
    expect(w.emitted("update:open")![0]).toEqual([false])
  })

  it("navigates with prev/next buttons", async () => {
    const w = mount(MediaLightbox, { props: { open: true, items, index: 0 } })
    await w.find('[aria-label="Next image"]').trigger("click")
    expect(w.find("img").attributes("src")).toBe("/media/b")
    await w.find('[aria-label="Previous image"]').trigger("click")
    expect(w.find("img").attributes("src")).toBe("/media/a")
  })

  it("emits error when image fails to load", async () => {
    const w = mount(MediaLightbox, { props: { open: true, items, index: 0 } })
    const img = w.find("img")
    await img.trigger("error")
    expect(w.emitted("error")).toBeTruthy()
  })
})
