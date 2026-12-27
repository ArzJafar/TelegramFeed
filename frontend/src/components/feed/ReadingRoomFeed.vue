<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { useI18n } from "vue-i18n"
import { RouterLink } from "vue-router"
import type { Channel, Category, Post } from "@/api/client"
import Icon from "@/components/Icon.vue"
import FeedArticle from "@/components/feed/FeedArticle.vue"
import FeedMoreDialog from "@/components/feed/FeedMoreDialog.vue"
import type { FeedCounts, FeedViewMode } from "@/components/feed/types"
import { useUiStore } from "@/stores/ui"
import { formatDate, formatNumber, formatTime } from "@/utils/format"
import { isImageMedia, postMediaList, safeAvatarUrl } from "@/utils/media"
import { derivePostContent, type DerivedPostContent } from "@/utils/postContent"

const props = defineProps<{
  posts: Post[]
  channels: Channel[]
  categories: Category[]
  selectedPost: Post | null
  selectedKey: string | null
  view: FeedViewMode
  channelId: number | null
  categoryId: number | null
  heading: string
  counts: FeedCounts
  loading: boolean
  loadingMore: boolean
  error: string | null
  emptyTitle: string
  emptyBody: string
  hasMore: boolean
  metaLoading: boolean
  metaError: string | null
  readerOpen: boolean
}>()

const emit = defineEmits<{
  (e: "select", post: Post): void
  (e: "update:readerOpen", value: boolean): void
  (e: "view", view: FeedViewMode): void
  (e: "channel", id: number | null): void
  (e: "category", id: number | null): void
  (e: "load-more"): void
  (e: "retry"): void
  (e: "retry-meta"): void
  (e: "reset"): void
  (e: "bookmark", post: Post): void
  (e: "read", post: Post, isRead: boolean): void
  (e: "start-review"): void
  (e: "mark-all"): void
  (e: "search"): void
  (e: "appearance"): void
}>()

const { t } = useI18n()
const ui = useUiStore()

const drawerOpen = ref(false)
const moreOpen = ref(false)
const tlScroll = ref<HTMLElement | null>(null)
const readerScroll = ref<HTMLElement | null>(null)
const readerScrolled = ref(false)

function initialSidebarCollapsed(): boolean {
  try {
    return localStorage.getItem("tf-sidebar-collapsed") === "1"
  } catch {
    return false
  }
}
const sidebarCollapsed = ref(initialSidebarCollapsed())

function toggleSidebar() {
  sidebarCollapsed.value = !sidebarCollapsed.value
  try {
    localStorage.setItem("tf-sidebar-collapsed", sidebarCollapsed.value ? "1" : "0")
  } catch {
    // ignore unavailable storage
  }
}

function onReaderScroll() {
  const el = readerScroll.value
  if (!el) return
  const next = Math.abs(el.scrollTop) > 96
  if (next !== readerScrolled.value) readerScrolled.value = next
}

watch(
  () => props.readerOpen,
  (open, previous) => {
    if (open && !previous) {
      readerScrolled.value = false
      readerScroll.value?.scrollTo({ top: 0 })
    }
  },
  { flush: "post" },
)

watch(
  () => props.selectedKey,
  () => {
    readerScrolled.value = false
    readerScroll.value?.scrollTo({ top: 0 })
  },
  { flush: "post" },
)

const channelMap = computed(() => new Map(props.channels.map((c) => [c.id, c])))
const derivedCache = new Map<string, DerivedPostContent>()
function derivedFor(post: Post): DerivedPostContent {
  const key = post.content
  const cached = derivedCache.get(key)
  if (cached) return cached
  const value = derivePostContent(post.content)
  if (derivedCache.size > 300) derivedCache.clear()
  derivedCache.set(key, value)
  return value
}

const postKey = (post: Post) => `${post.channel_id}:${post.message_id}`
const isSelected = (post: Post) => postKey(post) === props.selectedKey
const initialFor = (title: string) => [...(title || "?")][0] ?? "?"

function avatarFor(post: Post): string | undefined {
  const channel = channelMap.value.get(post.channel_id)
  return safeAvatarUrl(channel?.avatar_url)
}

const selectedAvatar = computed(() => {
  const post = props.selectedPost
  if (!post) return undefined
  return safeAvatarUrl(channelMap.value.get(post.channel_id)?.avatar_url)
})

const brandMark = computed(() => (ui.locale === "fa" ? "ت" : "T"))

const todaySummary = computed(() => {
  if (props.counts.unread <= 0) return t("feed.todaySummaryAllRead")
  const minutes = Math.max(1, Math.round(props.counts.unread * 0.7))
  return t("feed.todaySummaryUnread", {
    unread: formatNumber(props.counts.unread, ui.locale),
    total: formatNumber(props.counts.total, ui.locale),
    minutes: formatNumber(minutes, ui.locale),
  })
})

const themeActionLabel = computed(() =>
  ui.resolvedTheme === "dark" ? t("common.switchToLight") : t("common.switchToDark"),
)

function dayLabel(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return ""
  const now = new Date()
  const startToday = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const startDate = new Date(date.getFullYear(), date.getMonth(), date.getDate())
  const diffDays = Math.round((startToday.getTime() - startDate.getTime()) / 86_400_000)
  // Use the locale's calendar: Persian (Jalali) for fa, Gregorian for en.
  const formatted = formatDate(date, ui.locale, {
    weekday: "long",
    day: "numeric",
    month: "long",
  })
  if (diffDays === 0) return `${t("common.today")} · ${formatted}`
  if (diffDays === 1) return `${t("common.yesterday")} · ${formatted}`
  return formatted
}

const dayGroups = computed(() => {
  const groups: Array<{ key: string; label: string; posts: Post[] }> = []
  let last = ""
  for (const post of props.posts) {
    const date = new Date(post.sent_at)
    const key = Number.isNaN(date.getTime())
      ? "unknown"
      : `${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`
    if (!groups.length || key !== last) {
      groups.push({ key, label: dayLabel(post.sent_at), posts: [] })
      last = key
    }
    groups[groups.length - 1].posts.push(post)
  }
  return groups
})

function thumbFor(post: Post) {
  const list = postMediaList(post)
  const first = list.find((m) => isImageMedia(m, post))
  return first ? mediaUrlForSafe(first.file_id) : ""
}
function mediaUrlForSafe(fileId: string): string {
  const apiBase = import.meta.env.VITE_API_BASE || "/api/v1"
  return fileId ? `${apiBase}/media/${encodeURIComponent(fileId)}` : ""
}

function excerptFor(post: Post): string {
  const derived = derivedFor(post)
  if (derived.title) return derived.previewText ?? ""
  return derived.previewText ?? ""
}

function mediaOnlyLabel(post: Post): string {
  const count = postMediaList(post).length
  if (!count) return ""
  return count > 1
    ? t("common.imagesCount", { count: formatNumber(count, ui.locale) })
    : t("common.mediaOnly")
}

function onListScroll() {
  const el = tlScroll.value
  if (!el || props.loading || props.loadingMore || !props.hasMore) return
  const top = Math.abs(el.scrollTop)
  if (top + el.clientHeight >= el.scrollHeight - 260) emit("load-more")
}

function selectPost(post: Post) {
  emit("select", post)
  emit("update:readerOpen", true)
  drawerOpen.value = false
}

function setView(view: FeedViewMode) {
  emit("view", view)
  drawerOpen.value = false
}

function setChannel(id: number | null) {
  emit("channel", id)
  drawerOpen.value = false
}

function setCategory(id: number | null) {
  emit("category", id)
  drawerOpen.value = false
}

function onKeySelect(event: KeyboardEvent, post: Post) {
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault()
    selectPost(post)
  }
}

function countForChannel(id: number): number {
  return props.counts.channels[id] ?? 0
}
function countForCategory(id: number): number {
  return props.counts.categories[id] ?? 0
}
function viewActive(view: FeedViewMode): boolean {
  return props.view === view && props.channelId == null && props.categoryId == null
}
</script>

<template>
  <div
    class="tf-room"
    :class="{
      'is-sidebar-open': drawerOpen,
      'is-reader-open': readerOpen,
      'is-sidebar-collapsed': sidebarCollapsed,
    }"
  >
    <a class="tf-skip" href="#room-reader">{{ t("common.skipToContent") }}</a>

    <aside class="room-sidebar" :aria-label="t('sample.sidebarLabel')">
      <div class="room-side-head">
        <div class="room-brand-row">
          <div class="room-brand">
            <span class="room-brand-mark" aria-hidden="true">{{ brandMark }}</span>
            <div>
              <div class="room-brand-word">{{ t("common.appName") }}</div>
              <div class="room-brand-sub">{{ t("common.tagline") }}</div>
            </div>
          </div>
          <button
            class="room-icon-btn room-side-close"
            type="button"
            :aria-label="t('common.closeDrawer')"
            @click="drawerOpen = false"
          >
            <Icon name="close" :size="20" />
          </button>
        </div>
        <button
          class="room-search-btn search"
          type="button"
          @click="emit('search')"
        >
          <Icon name="search" :size="18" />
          <span>{{ t("common.searchPlaceholder") }}</span>
          <kbd dir="ltr">Ctrl K</kbd>
        </button>
      </div>

      <nav class="room-side-scroll" :aria-label="t('nav.primary')">
        <div class="room-side-heading">{{ t("nav.views") }}</div>
        <div class="room-nav-list">
          <button
            type="button"
            class="room-nav-row"
            :class="{ 'is-active': viewActive('all') }"
            :aria-current="viewActive('all') ? 'true' : undefined"
            @click="setView('all')"
          >
            <Icon name="feed" :size="16" />
            <span class="label">{{ t("nav.feed") }}</span>
            <span class="count">{{ formatNumber(counts.total, ui.locale) }}</span>
          </button>
          <button
            type="button"
            class="room-nav-row"
            :class="{ 'is-active': viewActive('unread') }"
            :aria-current="viewActive('unread') ? 'true' : undefined"
            @click="setView('unread')"
          >
            <Icon name="eye" :size="16" />
            <span class="label">{{ t("nav.unread") }}</span>
            <span class="count" :class="{ fresh: counts.unread > 0 }">
              {{ formatNumber(counts.unread, ui.locale) }}
            </span>
          </button>
          <button
            type="button"
            class="room-nav-row"
            :class="{ 'is-active': viewActive('bookmarked') }"
            :aria-current="viewActive('bookmarked') ? 'true' : undefined"
            @click="setView('bookmarked')"
          >
            <Icon name="bookmark" :size="16" />
            <span class="label">{{ t("nav.bookmarks") }}</span>
            <span class="count">{{ formatNumber(counts.bookmarked, ui.locale) }}</span>
          </button>
        </div>

        <div class="room-side-heading">{{ t("feed.channels") }}</div>
        <div class="room-nav-list">
          <button
            v-for="channel in channels"
            :key="channel.id"
            type="button"
            class="room-nav-row channel"
            :class="{ 'is-active': channelId === channel.id }"
            :aria-current="channelId === channel.id ? 'true' : undefined"
            :title="channel.title"
            @click="setChannel(channel.id)"
          >
            <img
              v-if="safeAvatarUrl(channel.avatar_url)"
              class="room-avatar-sm"
              :src="safeAvatarUrl(channel.avatar_url)"
              alt=""
              width="26"
              height="26"
              loading="lazy"
            />
            <span v-else class="room-avatar-dot" aria-hidden="true">{{ initialFor(channel.title) }}</span>
            <span class="label" dir="auto">{{ channel.title }}</span>
            <span
              class="count"
              :class="{ fresh: countForChannel(channel.id) > 0 }"
            >
              {{ formatNumber(countForChannel(channel.id), ui.locale) }}
            </span>
          </button>
          <p v-if="!channels.length && !metaLoading" class="room-side-note">
            {{ t("channels.emptyTitle") }}
          </p>
        </div>

        <div class="room-side-heading">{{ t("sample.categories") }}</div>
        <div class="room-nav-list">
          <button
            v-for="cat in categories"
            :key="cat.id"
            type="button"
            class="room-nav-row cat"
            :class="{ 'is-active': categoryId === cat.id }"
            :aria-current="categoryId === cat.id ? 'true' : undefined"
            @click="setCategory(cat.id)"
          >
            <Icon name="folder" :size="16" />
            <span class="label">{{ cat.name }}</span>
            <span
              class="count"
              :class="{ fresh: countForCategory(cat.id) > 0 }"
            >
              {{ formatNumber(countForCategory(cat.id), ui.locale) }}
            </span>
          </button>
          <p v-if="!categories.length && !metaLoading" class="room-side-note">
            {{ t("categories.emptyTitle") }}
          </p>
        </div>

        <p v-if="metaError" class="room-side-alert" role="alert">
          <span>{{ t("channels.failedLoad") }}</span>
          <button type="button" class="room-text-btn" @click="emit('retry-meta')">
            {{ t("common.retry") }}
          </button>
        </p>

        <section class="room-today" aria-labelledby="room-today-title">
          <h2 id="room-today-title">{{ t("common.today") }}</h2>
          <p>{{ todaySummary }}</p>
          <div class="room-today-actions">
            <button
              type="button"
              class="room-text-btn strong"
              :disabled="counts.unread === 0"
              @click="emit('start-review')"
            >
              {{ t("common.startReview") }}
            </button>
            <button
              type="button"
              class="room-text-btn"
              :disabled="counts.unread === 0"
              @click="emit('mark-all')"
            >
              {{ t("common.markAllRead") }}
            </button>
          </div>
        </section>
      </nav>

      <div class="room-side-foot">
        <div class="room-foot-links">
          <RouterLink :to="{ name: 'channels' }" class="room-foot-link">
            <Icon name="channels" :size="16" />
            <span>{{ t("nav.channels") }}</span>
          </RouterLink>
          <RouterLink :to="{ name: 'categories' }" class="room-foot-link">
            <Icon name="folder" :size="16" />
            <span>{{ t("nav.categories") }}</span>
          </RouterLink>
          <RouterLink :to="{ name: 'sync' }" class="room-foot-link">
            <Icon name="sync" :size="16" />
            <span>{{ t("nav.sync") }}</span>
          </RouterLink>
          <RouterLink :to="{ name: 'settings' }" class="room-foot-link">
            <Icon name="settings" :size="16" />
            <span>{{ t("nav.settings") }}</span>
          </RouterLink>
        </div>
        <div class="room-foot-actions">
          <button type="button" class="room-theme-row" @click="emit('appearance')">
            <Icon name="settings" :size="16" />
            <span>{{ t("common.appearance") }}</span>
          </button>
          <button
            type="button"
            class="room-theme-row"
            :aria-label="themeActionLabel"
            @click="ui.toggleTheme()"
          >
            <svg class="ico-sun" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
              <circle cx="12" cy="12" r="4" />
              <path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M19.1 4.9l-1.8 1.8M6.7 17.3l-1.8 1.8" />
            </svg>
            <svg class="ico-moon" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
              <path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z" />
            </svg>
            <span>{{ ui.resolvedTheme === "dark" ? t("common.light") : t("common.dark") }}</span>
          </button>
        </div>
      </div>
    </aside>

    <div class="room-scrim" aria-hidden="true" @click="drawerOpen = false" />

    <section class="room-timeline" :aria-label="t('sample.timelineLabel')">
      <header class="room-tl-head">
        <div class="room-tl-top">
          <button
            class="room-brand-btn"
            type="button"
            :aria-label="t('common.openDrawer')"
            @click="drawerOpen = true"
          >
            <span class="room-brand-word">{{ t("common.appName") }}</span>
            <Icon name="chevronDown" :size="16" />
          </button>
          <button
            class="room-icon-btn room-side-toggle"
            type="button"
            :aria-label="sidebarCollapsed ? t('common.expandSidebar') : t('common.collapseSidebar')"
            :aria-expanded="!sidebarCollapsed"
            :title="sidebarCollapsed ? t('common.expandSidebar') : t('common.collapseSidebar')"
            @click="toggleSidebar"
          >
            <Icon name="menu" :size="19" />
          </button>
          <div class="room-tl-title-wrap">
            <h1 :title="heading">{{ heading }}</h1>
            <span class="room-tl-count" aria-live="polite">
              {{ posts.length ? t("feed.count", { count: formatNumber(posts.length, ui.locale) }) : t("feed.noPosts") }}
            </span>
          </div>
          <div class="room-tl-actions">
            <button
              class="room-icon-btn search"
              type="button"
              :aria-label="t('common.search')"
              @click="emit('search')"
            >
              <Icon name="search" :size="19" />
            </button>
            <button
              class="room-icon-btn"
              type="button"
              :aria-label="t('common.appearance')"
              @click="emit('appearance')"
            >
              <Icon name="settings" :size="19" />
            </button>
            <button
              class="room-icon-btn"
              type="button"
              :aria-label="themeActionLabel"
              @click="ui.toggleTheme()"
            >
              <svg class="ico-sun" viewBox="0 0 24 24" width="19" height="19" aria-hidden="true">
                <circle cx="12" cy="12" r="4" />
                <path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M19.1 4.9l-1.8 1.8M6.7 17.3l-1.8 1.8" />
              </svg>
              <svg class="ico-moon" viewBox="0 0 24 24" width="19" height="19" aria-hidden="true">
                <path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z" />
              </svg>
            </button>
          </div>
        </div>
        <div class="room-chips" role="group" :aria-label="t('feed.title')">
          <button
            type="button"
            :class="{ 'is-active': view === 'all' && channelId == null && categoryId == null }"
            :aria-pressed="view === 'all' && channelId == null && categoryId == null"
            @click="setView('all')"
          >
            {{ t("common.all") }}
          </button>
          <button
            type="button"
            :class="{ 'is-active': view === 'unread' && channelId == null && categoryId == null }"
            :aria-pressed="view === 'unread' && channelId == null && categoryId == null"
            @click="setView('unread')"
          >
            {{ t("nav.unread") }}
          </button>
          <button
            type="button"
            :class="{ 'is-active': view === 'bookmarked' && channelId == null && categoryId == null }"
            :aria-pressed="view === 'bookmarked' && channelId == null && categoryId == null"
            @click="setView('bookmarked')"
          >
            {{ t("nav.bookmarks") }}
          </button>
        </div>
      </header>

      <div ref="tlScroll" class="room-tl-scroll" @scroll.passive="onListScroll">
        <div v-if="(loading || metaLoading) && !posts.length" class="room-skeletons" aria-busy="true">
          <div v-for="n in 4" :key="n" class="room-skeleton" />
        </div>

        <div v-else-if="error" class="room-empty" role="alert">
          <div class="room-empty-mark" aria-hidden="true"><Icon name="alert" :size="22" /></div>
          <h2>{{ t("feed.errorTitle") }}</h2>
          <p>{{ error }}</p>
          <button type="button" class="room-empty-btn" @click="emit('retry')">
            {{ t("common.retry") }}
          </button>
        </div>

        <div v-else-if="!posts.length" class="room-empty">
          <div class="room-empty-mark" aria-hidden="true"><Icon name="feed" :size="22" /></div>
          <h2>{{ emptyTitle }}</h2>
          <p>{{ emptyBody }}</p>
          <button type="button" class="room-empty-btn" @click="emit('reset')">
            {{ t("feed.showAll") }}
          </button>
        </div>

        <template v-else>
          <div class="room-tl-list">
            <template v-for="group in dayGroups" :key="group.key">
              <div class="room-day-label" role="presentation">{{ group.label }}</div>
              <article
                v-for="post in group.posts"
                :key="postKey(post)"
                data-feed-card
                :data-feed-key="postKey(post)"
                :data-focus="isSelected(post) ? 'true' : undefined"
                class="room-tl-item"
                :class="{ 'is-read': post.is_read, 'is-selected': isSelected(post) }"
                role="button"
                tabindex="0"
                :aria-current="isSelected(post) ? 'true' : undefined"
                :aria-label="`${post.is_read ? '' : t('post.unread') + ': '}${derivedFor(post).title || excerptFor(post) || mediaOnlyLabel(post)} — ${post.channel.title}`"
                @click="selectPost(post)"
                @keydown="onKeySelect($event, post)"
              >
                <div class="room-ti-meta">
                  <span class="room-ti-dot" aria-hidden="true" />
                  <img
                    v-if="avatarFor(post)"
                    class="room-ti-av"
                    :src="avatarFor(post)"
                    alt=""
                    width="20"
                    height="20"
                    loading="lazy"
                  />
                  <span v-else class="room-avatar-dot room-avatar-dot--xs" aria-hidden="true">
                    {{ initialFor(post.channel.title) }}
                  </span>
                  <span class="room-ti-channel" dir="auto">{{ post.channel.title }}</span>
                  <span class="room-ti-time">{{ formatTime(post.sent_at, ui.locale) }}</span>
                  <span
                    v-if="postMediaList(post).length > 1"
                    class="room-ti-gallery"
                  >
                    {{ t("common.imagesCount", { count: formatNumber(postMediaList(post).length, ui.locale) }) }}
                  </span>
                  <span
                    v-if="post.is_bookmarked"
                    class="room-ti-bm"
                    role="img"
                    :aria-label="t('common.bookmarked')"
                  >
                    <Icon name="bookmark" :size="13" />
                  </span>
                </div>
                <div class="room-ti-body" :class="{ 'no-thumb': !thumbFor(post) }">
                  <div class="room-ti-text">
                    <span v-if="derivedFor(post).title" class="room-ti-title" dir="auto">
                      {{ derivedFor(post).title }}
                    </span>
                    <p
                      v-if="excerptFor(post)"
                      class="room-ti-excerpt"
                      :class="{ 'is-lead-text': !derivedFor(post).title }"
                      dir="auto"
                    >
                      {{ excerptFor(post) }}
                    </p>
                    <span
                      v-else-if="!derivedFor(post).title"
                      class="room-ti-media-label"
                    >
                      <Icon name="image" :size="13" />
                      {{ mediaOnlyLabel(post) }}
                    </span>
                  </div>
                  <img
                    v-if="thumbFor(post)"
                    class="room-ti-thumb"
                    :src="thumbFor(post)"
                    alt=""
                    width="72"
                    height="54"
                    loading="lazy"
                    decoding="async"
                  />
                </div>
              </article>
            </template>
          </div>
          <p v-if="loadingMore" class="room-tl-end" aria-busy="true">{{ t("feed.loadingMore") }}</p>
          <button
            v-else-if="hasMore"
            type="button"
            class="room-more-btn"
            @click="emit('load-more')"
          >
            {{ t("feed.loadMore") }}
          </button>
          <p v-else class="room-tl-end">
            {{ t("feed.allLoaded", { count: formatNumber(posts.length, ui.locale) }) }}
          </p>
        </template>
      </div>
    </section>

    <article
      id="room-reader"
      class="room-reader"
      :aria-label="t('sample.readerLabel')"
    >
      <header class="room-reader-bar">
        <button
          class="room-icon-btn only-phone"
          type="button"
          :aria-label="t('common.back')"
          @click="emit('update:readerOpen', false)"
        >
          <Icon :name="ui.dir === 'rtl' ? 'chevronRight' : 'chevronLeft'" :size="20" />
        </button>
        <div v-if="selectedPost" class="room-reader-source" :class="{ 'is-scrolled': readerScrolled }">
          <img
            v-if="selectedAvatar"
            :src="selectedAvatar"
            alt=""
            width="22"
            height="22"
          />
          <b dir="auto">{{ selectedPost.channel.title }}</b>
          <span v-if="selectedPost.channel.category_name" class="keep" aria-hidden="true">·</span>
          <span v-if="selectedPost.channel.category_name" class="keep">
            {{ selectedPost.channel.category_name }}
          </span>
        </div>
        <div v-if="selectedPost" class="room-reader-actions">
          <button
            class="room-pill is-on"
            type="button"
            :class="{ 'is-bm': selectedPost.is_bookmarked }"
            :aria-pressed="selectedPost.is_bookmarked"
            :aria-label="selectedPost.is_bookmarked ? t('common.unbookmark') : t('common.bookmark')"
            :title="selectedPost.is_bookmarked ? t('common.unbookmark') : t('common.bookmark')"
            @click="emit('bookmark', selectedPost)"
          >
            <Icon name="bookmark" :size="17" />
            <span class="label">
              {{ selectedPost.is_bookmarked ? t("common.markedBookmark") : t("common.bookmark") }}
            </span>
          </button>
          <button
            class="room-pill is-on"
            type="button"
            :class="{ 'is-read': selectedPost.is_read }"
            :aria-pressed="selectedPost.is_read"
            :aria-label="selectedPost.is_read ? t('common.markUnread') : t('common.markRead')"
            :title="selectedPost.is_read ? t('common.markUnread') : t('common.markRead')"
            @click="emit('read', selectedPost, !selectedPost.is_read)"
          >
            <Icon name="check" :size="17" />
            <span class="label">
              {{ selectedPost.is_read ? t("post.read") : t("common.markRead") }}
            </span>
          </button>
          <a
            v-if="selectedPost.tg_link"
            class="room-pill"
            :href="selectedPost.tg_link"
            target="_blank"
            rel="noopener noreferrer"
            :aria-label="t('common.openInTelegram')"
            :title="t('common.openInTelegram')"
          >
            <Icon name="external" :size="17" />
            <span class="label">{{ t("feed.inTelegram") }}</span>
          </a>
        </div>
      </header>
      <div ref="readerScroll" class="room-reader-scroll" @scroll.passive="onReaderScroll">
        <div v-if="!selectedPost" class="room-empty room-empty--reader">
          <div class="room-empty-mark" aria-hidden="true"><Icon name="bookmark" :size="22" /></div>
          <h2>{{ t("feed.noPosts") }}</h2>
          <p>{{ t("sample.readerEmpty") }}</p>
        </div>
        <FeedArticle v-else :post="selectedPost" variant="article" />
      </div>
    </article>

    <nav class="room-tabbar" :aria-label="t('nav.mobile')">
      <button
        type="button"
        :class="{ 'is-active': view === 'all' && channelId == null && categoryId == null }"
        :aria-current="view === 'all' && channelId == null && categoryId == null ? 'page' : undefined"
        @click="emit('reset')"
      >
        <Icon name="feed" :size="21" />
        <span>{{ t("nav.feed") }}</span>
      </button>
      <button
        type="button"
        :class="{ 'is-active': view === 'bookmarked' && channelId == null && categoryId == null }"
        :aria-current="view === 'bookmarked' && channelId == null && categoryId == null ? 'page' : undefined"
        @click="setView('bookmarked')"
      >
        <Icon name="bookmark" :size="21" />
        <span>{{ t("nav.bookmarks") }}</span>
      </button>
      <button
        type="button"
        :class="{ 'is-active': drawerOpen }"
        @click="drawerOpen = true"
      >
        <Icon name="channels" :size="21" />
        <span>{{ t("nav.channels") }}</span>
      </button>
      <button type="button" @click="moreOpen = true">
        <Icon name="more" :size="21" />
        <span>{{ t("nav.more") }}</span>
      </button>
    </nav>

    <FeedMoreDialog
      v-model:open="moreOpen"
      :can-review="counts.unread > 0"
      @start-review="emit('start-review')"
      @mark-all-read="emit('mark-all')"
      @appearance="emit('appearance')"
    />
  </div>
</template>
