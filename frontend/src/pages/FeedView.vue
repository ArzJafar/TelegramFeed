<script setup lang="ts">
import { computed, onMounted, ref } from "vue"
import { api, type Channel, type Category } from "@/api/client"
import { useFeedStore } from "@/stores/feed"
import MessageCard from "@/components/MessageCard.vue"

const feed = useFeedStore()
const channels = ref<Channel[]>([])
const categories = ref<Category[]>([])
const loadingChannels = ref(false)

const hasFilters = computed(
  () => !!feed.search || feed.channel_id != null || feed.category_id != null || feed.is_read != null || feed.bookmarked != null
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
  feed.search = ""
  feed.channel_id = undefined
  feed.category_id = undefined
  feed.is_read = undefined
  feed.bookmarked = undefined
  feed.page = 1
  feed.fetchFeed()
}

function setUnread() {
  feed.channel_id = undefined
  feed.category_id = undefined
  feed.bookmarked = undefined
  feed.is_read = false
  feed.page = 1
  feed.fetchFeed()
}

function setBookmarks() {
  feed.channel_id = undefined
  feed.category_id = undefined
  feed.is_read = undefined
  feed.bookmarked = true
  feed.page = 1
  feed.fetchFeed()
}

onMounted(() => {
  loadMeta()
  feed.fetchFeed()
})
</script>

<template>
  <div class="flex h-full">
    <!-- Sidebar filters -->
    <aside class="w-60 shrink-0 overflow-y-auto border-r border-surface-800 bg-surface-900 p-4">
      <div class="space-y-1">
        <button
          @click="clearFilters"
          class="block w-full rounded-lg px-3 py-2 text-left text-sm hover:bg-surface-800"
        >
          All Feeds
        </button>
        <button
          @click="setUnread"
          class="block w-full rounded-lg px-3 py-2 text-left text-sm text-accent-dark hover:bg-surface-800"
        >
          Unread
        </button>
        <button
          @click="setBookmarks"
          class="block w-full rounded-lg px-3 py-2 text-left text-sm hover:bg-surface-800"
        >
          Bookmarks
        </button>
      </div>

      <div class="mt-6 text-xs font-semibold uppercase tracking-wide text-surface-500">Channels</div>
      <div class="mt-2 space-y-1">
        <button
          v-for="ch in channels"
          :key="ch.id"
          @click="feed.setChannel(ch.id)"
          class="block w-full truncate rounded-lg px-3 py-1.5 text-left text-sm text-surface-300 hover:bg-surface-800"
          :class="feed.channel_id === ch.id ? 'bg-surface-800 text-white' : ''"
        >
          {{ ch.title }}
        </button>
        <div v-if="!channels.length" class="px-3 text-xs text-surface-500">No channels yet</div>
      </div>

      <div class="mt-6 text-xs font-semibold uppercase tracking-wide text-surface-500">Categories</div>
      <div class="mt-2 space-y-1">
        <button
          v-for="cat in categories"
          :key="cat.id"
          @click="feed.setCategory(cat.id)"
          class="block w-full truncate rounded-lg px-3 py-1.5 text-left text-sm text-surface-300 hover:bg-surface-800"
          :class="feed.category_id === cat.id ? 'bg-surface-800 text-white' : ''"
        >
          {{ cat.name }}
        </button>
      </div>

      <div class="mt-6">
        <button
          v-if="hasFilters"
          @click="clearFilters"
          class="w-full rounded-lg border border-surface-700 px-3 py-1.5 text-sm text-surface-300 hover:bg-surface-800"
        >
          Clear filters
        </button>
      </div>
    </aside>

    <!-- Feed -->
    <div class="min-w-0 flex-1 overflow-y-auto p-6">
      <div class="mb-4 flex items-center justify-between">
        <h2 class="text-lg font-semibold">Feed</h2>
        <div class="flex items-center gap-2 text-sm text-surface-400">
          <span v-if="feed.loading">Loading…</span>
          <span v-else>{{ feed.total }} posts</span>
        </div>
      </div>

      <div v-if="feed.error" class="rounded-card border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300">
        {{ feed.error }}
      </div>

      <div v-if="feed.loading && !feed.items.length" class="space-y-4">
        <div v-for="n in 5" :key="n" class="h-40 animate-pulse rounded-card border border-surface-800 bg-surface-900"></div>
      </div>

      <div v-else-if="!feed.items.length && !feed.loading" class="rounded-card border border-dashed border-surface-700 p-12 text-center">
        <div class="text-4xl">📭</div>
        <div class="mt-3 font-medium">No posts found</div>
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
        <button
          :disabled="feed.page <= 1"
          @click="onPage(-1)"
          class="rounded-lg border border-surface-700 px-3 py-1.5 text-sm disabled:opacity-40"
        >
          Previous
        </button>
        <span class="text-sm text-surface-400">Page {{ feed.page }} / {{ feed.pages }}</span>
        <button
          :disabled="feed.page >= feed.pages"
          @click="onPage(1)"
          class="rounded-lg border border-surface-700 px-3 py-1.5 text-sm disabled:opacity-40"
        >
          Next
        </button>
      </div>
    </div>
  </div>
</template>
