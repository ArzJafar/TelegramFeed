import { defineStore } from "pinia"
import { ref, computed } from "vue"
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

  return {
    items, total, page, page_size, pages, loading, error,
    search, channel_id, category_id, is_read, bookmarked, sort,
    fetchFeed, applySearch, setChannel, setCategory, setReadState, setBookmarked, setSort, resetFilters, toggleBookmark, markRead,
  }
})
