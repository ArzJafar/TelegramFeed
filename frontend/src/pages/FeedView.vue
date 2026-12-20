<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue"
import { useRoute, useRouter } from "vue-router"
import MessageCard from "@/components/MessageCard.vue"
import { useFeedStore } from "@/stores/feed"
import { useToast } from "@/composables/useToast"
import { useFeedShortcuts } from "@/composables/useFeedShortcuts"
import { formatNumber } from "@/utils/format"
import type { Post } from "@/api/client"

type FeedFilter = "all" | "unread" | "bm"

const feed = useFeedStore()
const route = useRoute()
const router = useRouter()
const { show } = useToast()
const sentinel = ref<HTMLElement | null>(null)
const loadingMore = ref(false)

const channelId = ref<number | undefined>()
const routeFilter = ref<FeedFilter>("all")

const activeFilter = computed<FeedFilter>(() => {
  if (feed.bookmarked === true) return "bm"
  if (feed.is_read === false) return "unread"
  return "all"
})

const countLabel = computed(() => {
  if (feed.loading && !feed.items.length) return "در حال بارگذاری…"
  return feed.total ? `${formatNumber(feed.total)} پست` : "پستی یافت نشد"
})

function resolveFilter(value: unknown): FeedFilter {
  if (value === "unread" || value === "bm") return value
  return "all"
}

function resolveChannel(value: unknown): number | undefined {
  const raw = Array.isArray(value) ? value[0] : value
  const parsed = Number(raw)
  return Number.isFinite(parsed) && parsed > 0 ? parsed : undefined
}

function storeMatches(channel: number | undefined, filter: FeedFilter) {
  if (feed.channel_id !== channel) return false
  if (filter === "all") return feed.is_read === undefined && feed.bookmarked === undefined
  if (filter === "unread") return feed.is_read === false && feed.bookmarked === undefined
  return feed.is_read === undefined && feed.bookmarked === true
}

let firstRun = true

watch(
  [() => route.query.channel, () => route.query.filter],
  ([channel, filter]) => {
    const nextChannel = resolveChannel(channel)
    const nextFilter = resolveFilter(filter)
    channelId.value = nextChannel
    routeFilter.value = nextFilter
    if (firstRun) {
      firstRun = false
      void feed.applyView(nextChannel, nextFilter)
      return
    }
    if (storeMatches(nextChannel, nextFilter)) return
    void feed.applyView(nextChannel, nextFilter)
  },
  { immediate: true },
)

watch(
  () => feed.pendingPostKey,
  async (key) => {
    if (!key) return
    const element = await waitForPost(key)
    if (element) {
      element.scrollIntoView({ behavior: "smooth", block: "center" })
      element.focus({ preventScroll: true })
      feed.pendingPostKey = null
      return
    }
    show("این پست در صفحهٔ فعلی یافت نشد")
    feed.pendingPostKey = null
  },
)

async function waitForPost(key: string, attempts = 20): Promise<HTMLElement | null> {
  for (let attempt = 0; attempt < attempts; attempt += 1) {
    await nextTick()
    const element = document.querySelector<HTMLElement>(`[data-feed-key="${CSS.escape(key)}"]`)
    if (element) return element
    await new Promise((resolve) => setTimeout(resolve, 150))
  }
  return null
}

async function applyFilter(filter: FeedFilter) {
  await feed.applyView(channelId.value, filter)
  const query: Record<string, string> = {}
  if (channelId.value !== undefined) query.channel = String(channelId.value)
  if (filter !== "all") query.filter = filter
  await router.replace({ name: "feed", query })
}

function onBookmark(post: Post) {
  show(post.is_bookmarked ? "از نشانها برداشته شد" : "نشان شد")
  void feed.toggleBookmark(post)
}

function onRead(post: Post, isRead: boolean) {
  void feed.markRead(post, isRead)
}

function onOpen(post: Post) {
  if (post.tg_link) window.open(post.tg_link, "_blank", "noopener,noreferrer")
}

const shortcuts = useFeedShortcuts<Post>({
  items: feed.items,
  keyOf: (post) => `${post.channel_id}:${post.message_id}`,
  onRead: (post) => onRead(post, !post.is_read),
  onBookmark: (post) => onBookmark(post),
  onOpen,
})

watch(
  () => feed.items.length,
  () => shortcuts.reset(),
)

let observer: IntersectionObserver | null = null

async function loadMore() {
  if (loadingMore.value || feed.loading || feed.page >= feed.pages) return
  loadingMore.value = true
  try {
    await feed.loadMore()
  } finally {
    loadingMore.value = false
  }
}

onMounted(() => {
  observer = new IntersectionObserver(
    (entries) => {
      if (entries.some((entry) => entry.isIntersecting)) void loadMore()
    },
    { rootMargin: "240px" },
  )
  if (sentinel.value) observer.observe(sentinel.value)
})

watch(sentinel, (element) => {
  if (element) observer?.observe(element)
})

onBeforeUnmount(() => {
  observer?.disconnect()
})
</script>

<template>
  <div class="feed-page">
    <div class="bar">
      <div class="seg" role="group" aria-label="فیلتر خوراک">
        <button type="button" :class="{ on: activeFilter === 'all' }" :aria-pressed="activeFilter === 'all'" @click="applyFilter('all')">همه</button>
        <button type="button" :class="{ on: activeFilter === 'unread' }" :aria-pressed="activeFilter === 'unread'" @click="applyFilter('unread')">خوانده‌نشده</button>
        <button type="button" :class="{ on: activeFilter === 'bm' }" :aria-pressed="activeFilter === 'bm'" @click="applyFilter('bm')">نشان‌شده</button>
      </div>
      <span class="count" aria-live="polite">{{ countLabel }}</span>
    </div>

    <div v-if="feed.loading && !feed.items.length" class="feed-skeletons" aria-busy="true">
      <div v-for="n in 3" :key="n" class="skeleton"></div>
    </div>

    <div v-else-if="feed.error" class="empty" role="alert">
      <h3>خطا در بارگذاری خوراک</h3>
      <p>{{ feed.error }}</p>
      <button class="go" style="max-width:240px;margin-inline:auto" type="button" @click="feed.fetchFeed()">تلاش دوباره</button>
    </div>

    <div v-else-if="!feed.items.length" class="empty">
<h3>{{ activeFilter === 'bm' ? 'هنوز هیچ پستی نشان‌شده نیست' : activeFilter === 'unread' ? 'همهٔ پستها خوانده شده‌اند' : 'خوراک خالی است' }}</h3>
      <p>
        {{ activeFilter === 'all' ? 'کانال‌ها را اضافه کنید یا همگام‌سازی را اجرا کنید تا پیام‌ها اینجا نمایش داده شوند.' : 'فیلتر فعلی نتیجه‌ای ندارد.' }}
      </p>
      <button v-if="activeFilter !== 'all'" class="go" style="max-width:240px;margin-inline:auto" type="button" @click="applyFilter('all')">حذف فیلترها</button>
      <RouterLink v-else to="/channels" class="go" style="max-width:240px;margin-inline:auto">افزودن کانال</RouterLink>
    </div>

    <div v-else class="feed-list">
      <MessageCard
        v-for="post in feed.items"
        :key="`${post.channel_id}:${post.message_id}`"
        :post="post"
        @bookmark="onBookmark"
        @read="onRead"
      />
    </div>

    <div v-if="feed.items.length" class="feed-more-area">
      <div v-if="feed.page < feed.pages" ref="sentinel" class="sentinel" aria-hidden="true"></div>
      <div v-if="loadingMore" class="feed-skeletons" aria-busy="true">
        <div v-for="n in 3" :key="n" class="skeleton"></div>
      </div>
      <button v-else-if="feed.page < feed.pages" class="feed-more" type="button" @click="loadMore">نمایش بیشتر</button>
      <p v-else class="feed-end">همهٔ پستها را دیدید</p>
    </div>
  </div>
</template>