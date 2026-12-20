<script setup lang="ts">
import { ref } from "vue"
import { useFeedStore } from "@/stores/feed"
import { useAuthStore } from "@/stores/auth"
import Icon from "@/components/Icon.vue"
import Avatar from "@/components/ui/Avatar.vue"
import Button from "@/components/ui/Button.vue"

defineProps<{
  isRtl: boolean
  title: string
  subtitle?: string
}>()

const feed = useFeedStore()
const auth = useAuthStore()
const searchInput = ref("")

// Theme state
const theme = ref("light")
const dir = ref("ltr")

// Search enter handler
function onSubmit() {
  // Search is applied via the parent or store
}

// Search clear handler
function clearSearch() {
  searchInput.value = ""
}
</script>

<template>
  <header
    class="flex border-b border-[var(--line)] bg-[var(--surface)]/80 backdrop-blur"
    :dir="dir"
  >
    <div class="flex h-16 items-center gap-3 px-3 sm:px-4">
      <!-- Theme control -->
      <button
        class="rounded-md p-2 transition-colors hover:bg-[var(--surface2)]"
        @click="theme = theme === 'dark' ? 'light' : 'dark'"
        title="Switch theme"
        aria-label="Theme">
        ◐
      </button>

      <!-- Menu button (md and below) -->
      <button
        type="button"
        class="rounded-md p-2 transition-colors hover:bg-[var(--surface2)] md:hidden"
        aria-label="Menu"
        @click="$emit('toggle-mobile')">
        <Icon name="menu" :size="21" />
      </button>

      <!-- Page title -->
      <div class="min-w-0 flex-1">
        <h1 class="truncate text-base font-semibold text-[var(--ink)]">{{ $route?.name === 'feed' ? 'Feed' : title }}</h1>
      </div>

      <!-- Search -->
      <div class="relative flex-1 md:flex-none">
        <Icon name="search" class="pointer-events-none absolute top-1/2 start-3 -translate-y-1/2 text-[var(--muted)]" />
        <input
          v-model="searchInput"
          type="search"
          role="searchbox"
          :aria-label="dir === 'rtl' ? 'جستجو در پیام‌ها' : 'Search messages'"
          :placeholder="dir === 'rtl' ? 'جستجو…' : 'Search messages…'"
          class="w-full rounded-button border border-[var(--surface-700)] bg-[var(--surface-800)/60] py-2 pe-9 ps-9 text-sm text-[var(--surface-100)] placeholder:text-[var(--muted-200)] focus:border-[var(--accent)] focus:outline-none focus:ring-2 focus:ring-[var(--accent)/40]"
          @keyup.enter="onSubmit"
        />
        <button
          v-if="searchInput"
          type="button"
          class="absolute end-2 top-1/2 grid h-6 w-6 -translate-y-1/2 place-items-center rounded text-[var(--muted)] hover:bg-[var(--surface-700)] hover:text-[var(--ink)]"
          @click="clearSearch"
          aria-label="Clear search">
          <Icon name="close" :size="14" />
        </button>
        <kbd class="pointer-events-none absolute end-8 top-1/2 -translate-y-1/2 rounded border border-[var(--surface-700)] bg-[var(--surface-800)] px-1.5 py-0.5 text-[10px] text-[var(--muted-200)] lg:block">
          /
        </kbd>
      </div>

      <!-- Language toggle -->
      <button
        type="button"
        class="rounded-md p-2 transition-colors hover:bg-[var(--surface2)] ml-2"
        @click="dir = dir === 'rtl' ? 'ltr' : 'rtl'"
        title="Switch language direction"
        aria-label="Switch language">
        {{ dir === 'rtl' ? 'EN' : 'fa' }}
      </button>

      <!-- Profile -->
      <router-link
        to="/settings"
        class="flex items-center gap-2 rounded-button p-1 transition-colors hover:bg-[var(--surface2)]"
        aria-label="Profile and settings">
        <Avatar :label="auth.user?.username ?? 'U'" size="sm" />
        <span class="truncate max-w-[10rem] text-sm text-[var(--surface-200)]">{{ auth.user?.username ?? "—" }}</span>
      </router-link>
    </div>
  </header>
</template>

<script>
const fa = (n: number): string => Number(n).toLocaleString('fa-IR')
</script>