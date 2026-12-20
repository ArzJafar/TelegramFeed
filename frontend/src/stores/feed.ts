import { defineStore } from "pinia"
import { ref } from "vue"
import { api, type FeedResponse, type Post } from "@/api/client"

export const useFeedStore = defineStore("feed", () => {
  const items = ref<Post[]>([])
  const total = ref(0)
  const page = ref(1)
  const page_size = ref(50)
  const pages = ref(0)
  const loading = ref(false)
  const error = ref<string | null>(null)

  const search = ref("")
  const channel_id = ref<number | undefined>()
  const category_id = ref<number | undefined>()
  const is_read = ref<boolean | undefined>()
  const bookmarked = ref<boolean | undefined>()
  const sort = ref("-sent_at")

  const unread = ref(0)
  const digestChannels = ref<Array<{ id: number; title: string; count: number; color: string }>>([])
  const digestLoading = ref(true)
  const focusRequest = ref(0)
  const pendingPostKey = ref<string | null>(null)

  const channelColors = [265, 190, 22, 340, 160, 280, 15]
  function colorFor(id: number): string {
    return `hsl(${channelColors[id % channelColors.length]} 55% 42%)`
  }

  async function fetchFeed() {
    loading.value = true
    error.value = null
    try {
      const res: FeedResponse = await api.feed({
        page: page.value,
        page_size: page_size.value,
        channel_id: channel_id.value,
        category_id: category_id.value,
        is_read: is_read.value,
        bookmarked: bookmarked.value,
        search: search.value || undefined,
        sort: sort.value,
      })
      items.value = res.items
      total.value = res.total
      pages.value = res.pages
    } catch (e) {
      error.value = e instanceof Error ? e.message : "Failed to load feed"
    } finally {
      loading.value = false
    }
  }

  function applySearch() {
    page.value = 1
    fetchFeed()
  }

  function setChannel(id?: number) {
    channel_id.value = id
    page.value = 1
    fetchFeed()
  }

  function setCategory(id?: number) {
    category_id.value = id
    page.value = 1
    fetchFeed()
  }

  function setBookmarked(state?: boolean) {
    bookmarked.value = state
    page.value = 1
    fetchFeed()
  }

  function setSort(value: string) {
    sort.value = value
    page.value = 1
    fetchFeed()
  }

  function resetFilters() {
    search.value = ""
    channel_id.value = undefined
    category_id.value = undefined
    is_read.value = undefined
    bookmarked.value = undefined
    page.value = 1
    fetchFeed()
  }

  function setReadState(state?: boolean) {
    is_read.value = state
    page.value = 1
    fetchFeed()
  }

  function toggleBookmark(post: Post) {
    const key = { channel_id: post.channel_id, message_id: post.message_id }
    if (post.is_bookmarked) {
      api.unbookmark(key.channel_id, key.message_id).then(() => fetchFeed()).catch(() => {})
    } else {
      api.bookmark(key.channel_id, key.message_id).then(() => fetchFeed()).catch(() => {})
    }
  }

  async function markRead(post: Post, is_read: boolean) {
    await api.markRead([{ channel_id: post.channel_id, message_id: post.message_id }], is_read)
    await fetchFeed()
  }

  async function loadDigest() {
    digestLoading.value = true
    try {
      const [unreadRes, recent] = await Promise.all([
        api.feed({ is_read: false, page_size: 1 }),
        api.feed({ is_read: false, page_size: 50 }),
      ])
      unread.value = unreadRes.total
      const now = Date.now()
      const recent24 = recent.items.filter((p) => now - new Date(p.sent_at).getTime() < 24 * 60 * 60 * 1000)
      const source = recent24.length ? recent24 : recent.items
      const counts = new Map<number, number>()
      for (const post of source) counts.set(post.channel_id, (counts.get(post.channel_id) ?? 0) + 1)
      digestChannels.value = [...counts.entries()]
        .sort((a, b) => b[1] - a[1])
        .slice(0, 4)
        .map(([id, count]) => {
          const match = source.find((p) => p.channel_id === id)
          return {
            id,
            title: match?.channel.title ?? `Channel ${id}`,
            count,
            color: colorFor(id),
          }
        })
    } catch {
      unread.value = 0
      digestChannels.value = []
    } finally {
      digestLoading.value = false
    }
  }

  async function applyView(channelId?: number, filter: "all" | "unread" | "bm" = "all") {
    channel_id.value = channelId
    if (filter === "all") {
      is_read.value = undefined
      bookmarked.value = undefined
    } else if (filter === "unread") {
      is_read.value = false
      bookmarked.value = undefined
    } else {
      is_read.value = undefined
      bookmarked.value = true
    }
    page.value = 1
    sort.value = "-sent_at"
    await fetchFeed()
  }

  async function loadMore() {
    if (loading.value || page.value >= pages.value) return
    loading.value = true
    error.value = null
    try {
      const res: FeedResponse = await api.feed({
        page: page.value + 1,
        page_size: page_size.value,
        channel_id: channel_id.value,
        category_id: category_id.value,
        is_read: is_read.value,
        bookmarked: bookmarked.value,
        search: search.value || undefined,
        sort: sort.value,
      })
      items.value = [...items.value, ...res.items]
      total.value = res.total
      page.value = res.page
      pages.value = res.pages
    } catch (e) {
      error.value = e instanceof Error ? e.message : "Failed to load more posts"
    } finally {
      loading.value = false
    }
  }

  async function goOldestUnread() {
    is_read.value = false
    bookmarked.value = undefined
    sort.value = "sent_at"
    page.value = 1
    await fetchFeed()
    if (items.value[0]) {
      pendingPostKey.value = `${items.value[0].channel_id}:${items.value[0].message_id}`
    } else {
      focusRequest.value += 1
    }
  }

  async function markAllLoadedRead(): Promise<number> {
    const ids = items.value.filter((p) => !p.is_read).map((p) => ({ channel_id: p.channel_id, message_id: p.message_id }))
    if (!ids.length) return 0
    await api.markRead(ids, true)
    await fetchFeed()
    await loadDigest()
    return ids.length
  }

  return {
    items, total, page, page_size, pages, loading, error,
    search, channel_id, category_id, is_read, bookmarked, sort,
    unread, digestChannels, digestLoading, focusRequest, pendingPostKey,
    fetchFeed, applySearch, setChannel, setCategory, setReadState, setBookmarked, setSort, resetFilters, toggleBookmark, markRead,
    loadDigest, applyView, loadMore, goOldestUnread, markAllLoadedRead,
  }
})
