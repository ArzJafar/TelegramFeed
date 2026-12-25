import { describe, it, expect } from "vitest"
import { mount } from "@vue/test-utils"
import MessageCard from "./MessageCard.vue"
import type { Post } from "@/api/client"

const basePost = (over: Partial<Post>): Post => ({
  channel_id: 1,
  message_id: 2,
  grouped_id: null,
  sent_at: new Date().toISOString(),
  content: "",
  content_preview: "",
  media_type: null,
  media: null,
  views: 0,
  forwards: 0,
  replies: 0,
  is_read: false,
  is_bookmarked: false,
  tg_link: null,
  channel: { id: 1, title: "Tech Channel", username: "tech", category_name: null },
  ...over,
})

describe("MessageCard", () => {
  it("renders rich HTML content instead of literal markup", () => {
    const w = mount(MessageCard, { props: { post: basePost({ content: "<b>hello</b> world" }) } })
    expect(w.find("b").text()).toBe("hello")
    expect(w.text()).toContain("hello world")
    expect(w.html()).not.toContain("&lt;b&gt;")
  })

  it("marks unread state accessibly", () => {
    const w = mount(MessageCard, { props: { post: basePost({ content: "x" }) } })
    expect(w.text()).toContain("Unread message")
  })

  it("renders image media with lazy loading", () => {
    const w = mount(MessageCard, {
      props: {
        post: basePost({
          content: "",
          media_type: "photo",
          media: {
            file_id: "abc",
            original_name: "a.png",
            mime_type: "image/png",
            size_bytes: 1024,
            width: 10,
            height: 10,
            duration_sec: null,
          },
        }),
      },
    })
    expect(w.find("img").exists()).toBe(true)
    expect(w.find("img").attributes("loading")).toBe("lazy")
  })

  it("renders voice notes as audio", () => {
    const w = mount(MessageCard, {
      props: {
        post: basePost({
          content: "",
          media_type: "voice",
          media: {
            file_id: "v1",
            original_name: null,
            mime_type: "audio/ogg",
            size_bytes: 2048,
            width: null,
            height: null,
            duration_sec: 12,
          },
        }),
      },
    })
    expect(w.find("audio").exists()).toBe(true)
  })

  it("renders video media", () => {
    const w = mount(MessageCard, {
      props: {
        post: basePost({
          content: "",
          media_type: "video",
          media: {
            file_id: "vid1",
            original_name: "clip.mp4",
            mime_type: "video/mp4",
            size_bytes: 10000,
            width: 640,
            height: 480,
            duration_sec: 30,
          },
        }),
      },
    })
    expect(w.find("video").exists()).toBe(true)
  })

  it("renders documents as download links", () => {
    const w = mount(MessageCard, {
      props: {
        post: basePost({
          content: "",
          media_type: "document",
          media: {
            file_id: "d1",
            original_name: "file.pdf",
            mime_type: "application/pdf",
            size_bytes: 5000,
            width: null,
            height: null,
            duration_sec: null,
          },
        }),
      },
    })
    expect(w.find("a").exists()).toBe(true)
    expect(w.text()).toContain("file.pdf")
  })

  it("renders ordered photo albums as a gallery", () => {
    const mk = (id: string) => ({
      file_id: id,
      original_name: `${id}.png`,
      mime_type: "image/png",
      size_bytes: 100,
      width: 10,
      height: 10,
      duration_sec: null,
    })
    const w = mount(MessageCard, {
      props: {
        post: basePost({
          content: "album caption",
          media_type: "photo",
          media: mk("p0"),
          media_items: [mk("p0"), mk("p1"), mk("p2")],
        }),
      },
    })
    const imgs = w.findAll("img")
    expect(imgs).toHaveLength(3)
    expect(imgs[0].attributes("src")).toContain("p0")
    expect(imgs[1].attributes("src")).toContain("p1")
    expect(imgs[2].attributes("src")).toContain("p2")
    expect(w.findAll("button").some((b) => (b.attributes("aria-label") || "").includes("Enlarge image"))).toBe(true)
  })

  it("hides zero engagement counts for web posts", () => {
    const w = mount(MessageCard, { props: { post: basePost({ content: "x", views: 0, forwards: 0, replies: 0 }) } })
    expect(w.text()).not.toContain("0")
  })

  it("emits bookmark and read toggles", async () => {
    const w = mount(MessageCard, { props: { post: basePost({ content: "x" }) } })
    await w.findAll("button")[1].trigger("click")
    expect(w.emitted("read")).toBeTruthy()
  })
})
