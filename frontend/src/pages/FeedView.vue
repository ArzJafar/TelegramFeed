<script setup lang="ts">
import { computed, onMounted, ref } from "vue"
import { api, type Channel, type Category } from "@/api/client"
import { useFeedStore } from "@/stores/feed"
import MessageCard from "@/components/MessageCard.vue"
import Icon from "@/components/Icon.vue"
import Button from "@/components/ui/Button.vue"

const feed = useFeedStore()
const channels = ref<Channel[]>([])
const categories = ref<Category[]>([])
const loadingChannels = ref(false)

const hasFilters = computed(
  () => !!feed.search || feed.channel_id != null || feed.category_id != null || feed.is_read != null || feed.bookmarked != null,
)

const activeAll = computed(() => !hasFilters.value)
const activeUnread = computed(
  () => feed.is_read === false && feed.bookmarked == null && feed.channel_id == null && feed.category_id == null && !feed.search,
)
const activeBookmarks = computed(
  () => feed.bookmarked === true && feed.is_read == null && feed.channel_id == null && feed.category_id == null && !feed.search,
)

async function loadMeta() {
  loadingChannels.value = true
  try {
    const [ch, cats] = await Promise.all([api.channels(), api.categories()])
    channels.value = ch
    categories.value = cats
  } catch {
    // ignore; feed still loadable
  } finally {
    loadingChannels.value = false
  }
}

function onPage(delta: number) {
  feed.page = Math.max(1, feed.page + delta)
  feed.fetchFeed()
}

function clearFilters() {
  feed.resetFilters()
}

onMounted(() => {
  loadMeta()
  feed.fetchFeed()
})
</script>

<template>
  <div class="mx-auto w-full max-w-6xl p-4 sm:p-6">
    <div class="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h2 class="text-xl font-semibold text-surface-100">Feed</h2>
        <p class="text-sm text-surface-400">
          {{ feed.loading ? "Loading…" : `${feed.total} posts` }}
        </p>
      </div>
      <Button v-if="hasFilters" variant="outline" size="sm" @click="clearFilters">Clear filters</Button>
    </div>

    <!-- Quick filters -->
    <div class="mb-3 flex flex-wrap items-center gap-2">
      <button
        type="button"
        class="rounded-full border px-3 py-1 text-xs transition-colors"
        :class="activeAll ? 'border-accent bg-accent/15 text-accent' : 'border-surface-700 text-surface-300 hover:bg-surface-800'"
        @click="feed.resetFilters()"
      >
        All
      </button>
      <button
        type="button"
        class="rounded-full border px-3 py-1 text-xs transition-colors"
        :class="activeUnread ? 'border-accent bg-accent/15 text-accent' : 'border-surface-700 text-surface-300 hover:bg-surface-800'"
        @click="feed.setReadState(false)"
      >
        Unread
      </button>
      <button
        type="button"
        class="rounded-full border px-3 py-1 text-xs transition-colors"
        :class="activeBookmarks ? 'border-accent bg-accent/15 text-accent' : 'border-surface-700 text-surface-300 hover:bg-surface-800'"
        @click="feed.setBookmarked(true)"
      >
        Bookmarks
      </button>
    </div>

    <!-- Channel filter -->
    <div v-if="channels.length" class="mb-2 flex flex-wrap items-center gap-2">
      <span class="w-full text-[11px] font-semibold uppercase tracking-wide text-surface-500">Channels</span>
      <button
        v-for="ch in channels"
        :key="ch.id"
        type="button"
        class="max-w-full truncate rounded-full border px-3 py-1 text-xs transition-colors"
        :class="feed.channel_id === ch.id ? 'border-accent bg-accent/15 text-accent' : 'border-surface-700 text-surface-300 hover:bg-surface-800'"
        @click="feed.setChannel(feed.channel_id === ch.id ? undefined : ch.id)"
      >
        {{ ch.title }}
      </button>
    </div>

    <!-- Category filter -->
    <div v-if="categories.length" class="mb-4 flex flex-wrap items-center gap-2">
      <span class="w-full text-[11px] font-semibold uppercase tracking-wide text-surface-500">Categories</span>
      <button
        v-for="cat in categories"
        :key="cat.id"
        type="button"
        class="max-w-full truncate rounded-full border px-3 py-1 text-xs transition-colors"
        :class="feed.category_id === cat.id ? 'border-accent bg-accent/15 text-accent' : 'border-surface-700 text-surface-300 hover:bg-surface-800'"
        @click="feed.setCategory(feed.category_id === cat.id ? undefined : cat.id)"
      >
        {{ cat.name }}
      </button>
    </div>

    <div v-if="feed.error" class="mb-4 rounded-card border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300">
      {{ feed.error }}
    </div>

    <div v-if="feed.loading && !feed.items.length" class="space-y-4">
      <div v-for="n in 5" :key="n" class="h-40 animate-pulse rounded-card border border-surface-800 bg-surface-900"></div>
    </div>

    <div v-else-if="!feed.items.length && !feed.loading" class="rounded-card border border-dashed border-surface-700 p-12 text-center">
      <div class="mx-auto grid h-12 w-12 place-items-center rounded-full bg-surface-800 text-surface-400">
        <Icon name="feed" :size="24" />
      </div>
      <div class="mt-3 font-medium text-surface-200">No posts found</div>
      <div class="mt-1 text-sm text-surface-400">Add and sync a channel to see messages here.</div>
    </div>

    <div v-else class="space-y-4">
      <MessageCard
        v-for="post in feed.items"
        :key="`${post.channel_id}:${post.message_id}`"
        :post="post"
        @bookmark="feed.toggleBookmark"
        @read="feed.markRead"
      />
    </div>

    <div v-if="feed.pages > 1" class="mt-6 flex items-center justify-center gap-3">
      <Button variant="outline" size="sm" :disabled="feed.page <= 1" @click="onPage(-1)">Previous</Button>
      <span class="text-sm text-surface-400">Page {{ feed.page }} / {{ feed.pages }}</span>
      <Button variant="outline" size="sm" :disabled="feed.page >= feed.pages" @click="onPage(1)">Next</Button>
    </div>

    <p v-if="loadingChannels" class="mt-4 text-center text-xs text-surface-500">Loading channels…</p>
  </div>
</template>
