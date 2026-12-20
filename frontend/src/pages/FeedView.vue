<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue"
import { api, type Channel, type Category } from "@/api/client"
import { useFeedStore } from "@/stores/feed"
import MessageCard from "@/components/MessageCard.vue"
import Icon from "@/components/Icon.vue"
import Button from "@/components/ui/Button.vue"

const feed = useFeedStore()

// Digest state - count unread items
function countUnread(): number {
  let c = 0
  feed.items.forEach(p => { if (!p.is_read) c++ })
  return c
}
const unreadCount = computed<number>(countUnread)
const estimatedMinutes = computed(() => Math.max(1, Math.round(unreadCount.value * 0.7)))

// Lightbox state
const lightbox = ref<string | null>(null)

// Focus index for keyboard navigation
const focusI = ref(0)

// Digest visibility based on screen width
const isDesktop = ref(window.innerWidth >= 1180)
watch(() => window.innerWidth, (w) => { isDesktop.value = w >= 1180 })
</script>

<template>
  <div class="min-h-screen bg-[var(--bg)] text-[var(--ink)] antialiased">
    <div class="grid grid-cols-1 lg:grid-cols-3 gap-0">

      <!-- LEFT SIDEBAR -->
      <nav class="rail bg-[var(--surface)] border-r border-[var(--line)] flex flex-col h-screen p-4 pt-6 select-none">
        <div class="logo mb-4">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 6h16M4 12h16M4 18h10"/></svg>
          <span class="ml-2 text-sm font-medium text-[var(--ink)]">TelegramFeed</span>
        </div>

        <div class="bar mb-4">
          <div class="seg" :class="['on']">
            <button data-f="all" class="on">همه</button>
            <button data-f="unread">خوانده‌نشده</button>
            <button data-f="bm">نشان‌شده</button>
          </div>
          <span class="count" id="count">{{ unreadCount > 0 ? `${unreadCount} پست` : 'همه‌چیز را خوانده‌اید' }}</span>
        </div>

        <div class="day mb-4" style="color: var(--muted); font-size: 12px; font-weight: 600;">
          امروز
        </div>

        <div class="text-center text-xs text-[var(--muted)] mb-3">
          <div>J/K: حرکت بین پست‌ها</div>
          <div>E: خوانده‌شد</div>
          <div>B: نشان‌کردن</div>
          <div>O: باز کردن در تلگرام</div>
          <div>/: جستجو</div>
        </div>

        <div class="set mt-4 gap-2">
          <button class="flex-1 height-10 border rounded-md font-medium text-sm hover:text-[var(--accent)]">تنظیمات</button>
          <button class="flex-1 height-10 border rounded-md font-medium text-sm hover:text-red-400">خارج شوال</button>
        </div>
      </nav>

      <!-- MAIN -->
      <main class="col-span-2 bg-[var(--surface)] min-w-0 pb-8">
        <div class="max-w-[680px] mx-auto">

          <header class="mb-2 border-b border-[var(--line)] pb-1">
            <div class="top flex items-center gap-2 flex-wrap">
              <h2 class="text-xl font-semibold text-[var(--ink)]">Feed</h2>
            </div>
            <div class="mb-1 flex flex-wrap items-center gap-1">
              <button type="button" class="rounded-full border px-2 py-1 text-[10px] transition-colors"
                :class="true ? 'border-accent bg-accent/15 text-accent' : 'border-surface-700 text-surface-300 hover:bg-surface-800'"
                @click="feed.resetFilters()">All</button>
              <button type="button" class="rounded-full border px-2 py-1 text-[10px] transition-colors"
                @click="feed.is_read = !feed.is_read">Unread</button>
              <button type="button" class="rounded-full border px-2 py-1 text-[10px] transition-colors"
                @click="feed.bookmarked = !feed.bookmarked">Bookmarks</button>
            </div>
          </header>

          <div class="space-y-2 p-2">
            <div v-if="feed.loading && !feed.items.length" class="space-y-1">
              <div v-for="n in 3" :key="n" class="h-8 animate-pulse rounded-md bg-[var(--surface-800)] text-[var(--muted)]"></div>
            </div>

            <div v-else-if="!feed.items.length && !feed.loading" class="rounded-md border border-dashed border-[var(--line)] p-2 text-center">
              <div class="mx-auto grid h-6 w-6 place-items-center rounded-md bg-[var(--surface-800)] text-[var(--muted)] text-14">
                <Icon name="feed" :size="12" />
              </div>
              <div class="mt-1 font-medium text-[var(--surface-200)]">No posts found</div>
              <div class="mt-1 text-[var(--muted)]">Add and sync a channel to see messages here.</div>
            </div>

            <div v-else class="space-y-1">
              <MessageCard
                v-for="post in feed.items"
                :key="`${post.channel_id}:${post.message_id}`"
                :post="post"
                @bookmark="feed.toggleBookmark"
                @read="feed.markRead"
              />
            </div>
          </div>
        </div>
      </main>

      <!-- DIGEST PANEL (desktop only) -->
      <aside
        v-show="isDesktop"
        class="panel bg-[var(--surface)] border-l border-[var(--line)] sticky top-0 h-screen overflow-auto z-20"
      >
        <div class="p-2">
          <div class="card mb-1">
            <div class="mb-0">
              <div class="big" id="bigUnDesktop">{{ unreadCount > 0 ? unreadCount : 0 }}</div>
              <p class="text-sm text-[var(--muted)]" id="etaDesktop">
                {{ estimatedMinutes }} دقیقه تا به‌روز شدن
              </p>
            </div>
            <button class="go w-full mb-1">شروع مرور</button>
          </div>

          <div class="card text-sm">
            <h3>پرتحرک‌ترین کانال‌ها</h3>
            <div id="activityDesktop"></div>
          </div>

          <div class="card text-sm">
            <h3>میانبرها</h3>
            <p>J / K حرکت بین پست‌ها · E خوانده‌شد · B نشان‌کردن · O باز کردن در تلگرام · Esc بستن</p>
          </div>
        </div>
      </aside>
    </div>

    <!-- Lightbox -->
    <div v-if="lightbox" class="fixed inset-0 z-50 grid place-items-center bg-black/80 p-4 backdrop-blur-sm" role="dialog" aria-modal="true" aria-label="Image preview" @click.self="lightbox = null">
      <img :src="lightbox" alt="" class="max-h-[90vh] max-w-full rounded-lg shadow-2xl" />
      <button type="button" class="absolute end-4 top-4 grid h-8 w-8 place-items-center rounded-full bg-[var(--surface-900]/80 text-[var(--muted-200)] hover:bg-[var(--surface-800)]" aria-label="Close preview" @click="lightbox = null">
        <Icon name="close" :size="18" />
      </button>
    </div>

    <div class="toast" id="toast" role="status" aria-live="polite"></div>
  </div>

<script>
const fa = n => Number(n).toLocaleString('fa-IR')
</script>