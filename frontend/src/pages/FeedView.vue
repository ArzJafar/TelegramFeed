<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from "vue"
import { useI18n } from "vue-i18n"
import { useRoute, useRouter } from "vue-router"
import { api, type Channel, type Category, type Post } from "@/api/client"
import AppearanceDialog from "@/components/AppearanceDialog.vue"
import FrontPageFeed from "@/components/feed/FrontPageFeed.vue"
import ReadingRoomFeed from "@/components/feed/ReadingRoomFeed.vue"
import type { FeedCounts, FeedViewMode } from "@/components/feed/types"
import { useFeedShortcuts } from "@/composables/useFeedShortcuts"
import { useToast } from "@/composables/useToast"
import { useFeedStore } from "@/stores/feed"
import { useUiStore } from "@/stores/ui"
import { formatNumber } from "@/utils/format"

const { t } = useI18n()
const ui = useUiStore()
const feed = useFeedStore()
const route = useRoute()
const router = useRouter()
const { show } = useToast()

const channels = ref<Channel[]>([])
const categories = ref<Category[]>([])
const metaLoading = ref(true)
const metaError = ref<string | null>(null)

const view = ref<FeedViewMode>("all")
const channelId = ref<number | null>(null)
const categoryId = ref<number | null>(null)
const selectedKey = ref<string | null>(null)
const readerOpen = ref(false)
const showAppearance = ref(false)
const loadingMore = ref(false)

const counts = ref<FeedCounts>({
  total: 0,
  unread: 0,
  bookmarked: 0,
  channels: {},
  categories: {},
})

const postKey = (post: Post) => `${post.channel_id}:${post.message_id}`

const selectedPost = computed<Post | null>(() => {
  if (!feed.items.length) return null
  return (
    feed.items.find((post) => postKey(post) === selectedKey.value) ??
    feed.items[0] ??
    null
  )
})

const hasMore = computed(() => feed.page < feed.pages)

const heading = computed(() => {
  if (channelId.value != null) {
    return channels.value.find((c) => c.id === channelId.value)?.title ?? t("feed.allPosts")
  }
  if (categoryId.value != null) {
    return categories.value.find((c) => c.id === categoryId.value)?.name ?? t("feed.allCategories")
  }
  if (view.value === "unread") return t("nav.unread")
  if (view.value === "bookmarked") return t("nav.bookmarks")
  return t("nav.feed")
})

const categoryName = computed(
  () => categories.value.find((c) => c.id === categoryId.value)?.name ?? "",
)

const emptyTitle = computed(() => {
  if (view.value === "bookmarked") return t("feed.emptyBookmarksTitle")
  if (view.value === "unread") return t("feed.emptyUnreadTitle")
  if (channelId.value != null) return t("feed.emptyChannelTitle")
  if (categoryId.value != null) return t("feed.emptyCategoryTitle", { name: categoryName.value })
  return t("feed.emptyAllTitle")
})

const emptyBody = computed(() => {
  if (view.value === "bookmarked") return t("feed.emptyBookmarksBody")
  if (view.value === "unread") return t("feed.emptyUnreadBody")
  if (channelId.value != null) return t("feed.emptyChannelBody")
  if (categoryId.value != null) return t("feed.emptyCategoryBody", { name: categoryName.value })
  return t("feed.emptyAllBody")
})

function resolveView(raw: unknown): FeedViewMode {
  const value = Array.isArray(raw) ? raw[0] : raw
  if (value === "unread") return "unread"
  if (value === "bm" || value === "bookmarked") return "bookmarked"
  return "all"
}

function resolveId(raw: unknown): number | null {
  const value = Array.isArray(raw) ? raw[0] : raw
  const parsed = Number(value)
  return Number.isFinite(parsed) && parsed > 0 ? parsed : null
}

function parseRoute() {
  return {
    view: resolveView(route.query.filter),
    channelId: resolveId(route.query.channel),
    categoryId: resolveId(route.query.category),
  }
}

function sameAsLocal(next: { view: FeedViewMode; channelId: number | null; categoryId: number | null }) {
  return (
    next.view === view.value &&
    next.channelId === channelId.value &&
    next.categoryId === categoryId.value
  )
}

async function syncSelection() {
  if (!feed.items.length) {
    selectedKey.value = null
    return
  }
  if (!selectedKey.value || !feed.items.some((post) => postKey(post) === selectedKey.value)) {
    selectedKey.value = postKey(feed.items[0])
  }
}

async function applyState(next: {
  view?: FeedViewMode
  channelId?: number | null
  categoryId?: number | null
  updateRoute?: boolean
}) {
  if (next.view !== undefined) view.value = next.view
  if (next.channelId !== undefined) channelId.value = next.channelId
  if (next.categoryId !== undefined) categoryId.value = next.categoryId

  feed.channel_id = channelId.value ?? undefined
  feed.category_id = categoryId.value ?? undefined
  feed.is_read = view.value === "unread" ? false : undefined
  feed.bookmarked = view.value === "bookmarked" ? true : undefined
  feed.page = 1
  feed.sort = "-sent_at"
  await feed.fetchFeed()
  await syncSelection()
  if (next.updateRoute !== false) await pushQuery()
}

async function pushQuery() {
  const query: Record<string, string> = {}
  if (channelId.value != null) query.channel = String(channelId.value)
  if (categoryId.value != null) query.category = String(categoryId.value)
  if (view.value === "unread") query.filter = "unread"
  else if (view.value === "bookmarked") query.filter = "bm"
  await router.replace({ name: "feed", query })
}

let routeInitialized = false
watch(
  () => [route.query.channel, route.query.category, route.query.filter] as const,
  async () => {
    if (route.name !== "feed") return
    const next = parseRoute()
    if (routeInitialized && sameAsLocal(next)) return
    routeInitialized = true
    await applyState(next)
  },
  { immediate: true },
)

watch(
  () => feed.pendingPostKey,
  async (key) => {
    if (!key) return
    for (let attempt = 0; attempt < 24; attempt += 1) {
      await nextTick()
      const match = feed.items.find((post) => postKey(post) === key)
      if (match) {
        selectedKey.value = key
        readerOpen.value = true
        feed.pendingPostKey = null
        await nextTick()
        const element = document.querySelector<HTMLElement>(
          `[data-feed-key="${CSS.escape(key)}"]`,
        )
        element?.scrollIntoView({ behavior: "smooth", block: "center" })
        element?.focus({ preventScroll: true })
        return
      }
      if (!feed.loading && attempt > 2) break
      await new Promise((resolve) => setTimeout(resolve, 150))
    }
    show(t("feed.postNotFound"))
    feed.pendingPostKey = null
  },
)

async function loadCounts() {
  try {
    const base: Array<Promise<{ total: number }>> = [
      api.feed({ page_size: 1 }),
      api.feed({ is_read: false, page_size: 1 }),
      api.feed({ bookmarked: true, page_size: 1 }),
      ...channels.value.map((channel) =>
        api.feed({ channel_id: channel.id, is_read: false, page_size: 1 }),
      ),
      ...categories.value.map((category) =>
        api.feed({ category_id: category.id, is_read: false, page_size: 1 }),
      ),
    ]
    const results = await Promise.all(base)
    const channelCounts: Record<number, number> = {}
    const categoryCounts: Record<number, number> = {}
    channels.value.forEach((channel, index) => {
      channelCounts[channel.id] = results[3 + index]?.total ?? 0
    })
    categories.value.forEach((category, index) => {
      categoryCounts[category.id] = results[3 + channels.value.length + index]?.total ?? 0
    })
    counts.value = {
      total: results[0]?.total ?? 0,
      unread: results[1]?.total ?? 0,
      bookmarked: results[2]?.total ?? 0,
      channels: channelCounts,
      categories: categoryCounts,
    }
  } catch {
    // Keep the last known counts when a background refresh fails.
  }
}

async function loadMeta() {
  metaLoading.value = true
  metaError.value = null
  try {
    const [chs, cats] = await Promise.all([api.channels(), api.categories()])
    channels.value = chs
    categories.value = cats
    await loadCounts()
  } catch {
    metaError.value = t("channels.failedLoad")
  } finally {
    metaLoading.value = false
  }
}

onMounted(() => {
  void loadMeta()
})

async function refreshAfterAction() {
  await Promise.all([feed.fetchFeed(), loadCounts(), feed.loadDigest()])
  await syncSelection()
}

async function toggleBookmark(post: Post) {
  const was = post.is_bookmarked
  try {
    if (was) {
      await api.unbookmark(post.channel_id, post.message_id)
    } else {
      await api.bookmark(post.channel_id, post.message_id)
    }
    show(was ? t("feed.bookmarkRemoved") : t("feed.bookmarkAdded"))
    await refreshAfterAction()
  } catch {
    show(t("feed.saveError"))
  }
}

async function markRead(post: Post, isRead: boolean) {
  try {
    await api.markRead(
      [{ channel_id: post.channel_id, message_id: post.message_id }],
      isRead,
    )
    show(isRead ? t("feed.readMarked") : t("feed.unreadMarked"))
    await refreshAfterAction()
  } catch {
    show(t("feed.saveError"))
  }
}

async function loadMore() {
  if (loadingMore.value || feed.loading || !hasMore.value) return
  loadingMore.value = true
  try {
    await feed.loadMore()
    await syncSelection()
  } finally {
    loadingMore.value = false
  }
}

async function markAllLoaded() {
  try {
    const count = await feed.markAllLoadedRead()
    show(
      count > 0
        ? t("feed.markedAll", { count: formatNumber(count, ui.locale) })
        : t("feed.nothingOnPage"),
    )
    await Promise.all([loadCounts(), feed.loadDigest()])
    await syncSelection()
  } catch {
    show(t("feed.saveError"))
  }
}

async function startReview() {
  try {
    feed.channel_id = undefined
    feed.category_id = undefined
    channelId.value = null
    categoryId.value = null
    await feed.goOldestUnread()
    view.value = "unread"
    if (feed.items[0]) {
      selectedKey.value = postKey(feed.items[0])
      readerOpen.value = true
      show(t("feed.reviewStartedToast"))
    } else {
      selectedKey.value = null
      show(t("feed.nothingUnread"))
    }
    await pushQuery()
  } catch {
    show(t("feed.saveError"))
  }
}

function setView(next: FeedViewMode) {
  void applyState({ view: next, channelId: null, categoryId: null })
}

function setChannel(id: number | null) {
  void applyState({
    channelId: id,
    categoryId: null,
    view: id == null ? view.value : "all",
  })
}

function setCategory(id: number | null) {
  void applyState({
    categoryId: id,
    channelId: null,
    view: "all",
  })
}

function resetFilters() {
  readerOpen.value = false
  void applyState({ view: "all", channelId: null, categoryId: null })
}

function selectPost(post: Post) {
  selectedKey.value = postKey(post)
}

function openTelegram(post: Post) {
  if (post.tg_link) window.open(post.tg_link, "_blank", "noopener,noreferrer")
}

useFeedShortcuts<Post>({
  items: () => feed.items,
  keyOf: postKey,
  onRead: (post) => void markRead(post, !post.is_read),
  onBookmark: (post) => void toggleBookmark(post),
  onOpen: openTelegram,
  onFocus: (post) => {
    selectedKey.value = postKey(post)
  },
})

// The reader surface changes shape between directions; keep the selected post
// and route filters, but avoid carrying a stale modal-open state across them.
watch(
  () => ui.style,
  () => {
    readerOpen.value = false
  },
)

function retryFeed() {
  void feed.fetchFeed().then(() => syncSelection())
}

const feedProps = computed(() => ({
  posts: feed.items,
  channels: channels.value,
  categories: categories.value,
  selectedPost: selectedPost.value,
  selectedKey: selectedKey.value,
  view: view.value,
  channelId: channelId.value,
  categoryId: categoryId.value,
  heading: heading.value,
  counts: counts.value,
  loading: feed.loading,
  loadingMore: loadingMore.value,
  error: feed.error,
  emptyTitle: emptyTitle.value,
  emptyBody: emptyBody.value,
  hasMore: hasMore.value,
  metaLoading: metaLoading.value,
  metaError: metaError.value,
  readerOpen: readerOpen.value,
}))
</script>

<template>
  <ReadingRoomFeed
    v-if="ui.style === 'a'"
    v-bind="feedProps"
    @select="selectPost"
    @update:readerOpen="readerOpen = $event"
    @view="setView"
    @channel="setChannel"
    @category="setCategory"
    @load-more="loadMore"
    @retry="retryFeed"
    @retry-meta="loadMeta"
    @reset="resetFilters"
    @bookmark="toggleBookmark"
    @read="markRead"
    @start-review="startReview"
    @mark-all="markAllLoaded"
    @search="ui.openPalette()"
    @appearance="showAppearance = true"
  />
  <FrontPageFeed
    v-else
    v-bind="feedProps"
    @select="selectPost"
    @update:readerOpen="readerOpen = $event"
    @view="setView"
    @channel="setChannel"
    @category="setCategory"
    @load-more="loadMore"
    @retry="retryFeed"
    @retry-meta="loadMeta"
    @reset="resetFilters"
    @bookmark="toggleBookmark"
    @read="markRead"
    @start-review="startReview"
    @mark-all="markAllLoaded"
    @search="ui.openPalette()"
    @appearance="showAppearance = true"
  />

  <AppearanceDialog v-model:open="showAppearance" />
</template>
