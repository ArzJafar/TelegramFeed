import { describe, it, expect } from "vitest"
import { mount } from "@vue/test-utils"
import RichText from "./RichText.vue"

describe("RichText sanitization", () => {
  it("renders allowed formatting", () => {
    const w = mount(RichText, { props: { content: "<b>bold</b> and <i>italic</i>" } })
    expect(w.find("b").text()).toBe("bold")
    expect(w.find("i").text()).toBe("italic")
  })

  it("strips script tags and their content", () => {
    const w = mount(RichText, { props: { content: '<script>alert("xss")</script>safe' } })
    expect(w.html()).not.toContain("<script")
    expect(w.text()).toContain("safe")
  })

  it("strips event handler attributes", () => {
    const w = mount(RichText, { props: { content: '<b onclick="alert(1)">hi</b>' } })
    expect(w.html()).not.toContain("onclick")
    expect(w.find("b").text()).toBe("hi")
  })

  it("blocks javascript: links but keeps text", () => {
    const w = mount(RichText, { props: { content: '<a href="javascript:alert(1)">click</a>' } })
    expect(w.html()).not.toContain("javascript:")
    expect(w.text()).toContain("click")
  })

  it("hardens http(s) links with target and rel", () => {
    const w = mount(RichText, { props: { content: '<a href="https://example.com">ok</a>' } })
    const a = w.find("a")
    expect(a.attributes("href")).toBe("https://example.com")
    expect(a.attributes("target")).toBe("_blank")
    expect(a.attributes("rel")).toContain("noopener")
  })

  it("unwraps unknown inline tags instead of dropping their text", () => {
    const w = mount(RichText, {
      props: { content: "<span>span text</span><tg-spoiler>hidden</tg-spoiler> and <s>gone</s>" },
    })
    expect(w.text()).toContain("span text")
    expect(w.text()).toContain("hidden")
    expect(w.find("s").text()).toBe("gone")
  })
})
