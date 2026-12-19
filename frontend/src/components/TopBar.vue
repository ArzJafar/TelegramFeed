<script setup lang="ts">
import { computed, ref, watch, onMounted, onBeforeUnmount } from "vue"
import { useFeedStore } from "@/stores/feed"
import { useAuthStore } from "@/stores/auth"
import Icon from "@/components/Icon.vue"
import Avatar from "@/components/ui/Avatar.vue"

const props = defineProps<{
  isRtl: boolean
  title: string
  subtitle?: string
}>()

const emit = defineEmits<{
  (e: "toggle-mobile"): void
  (e: "toggle-sidebar"): void
  (e: "toggle-lang"): void
}>()

const feed = useFeedStore()
const auth = useAuthStore()
const searchInput = ref("")
const searchEl = ref<HTMLInputElement | null>(null)
const mobileSearchOpen = ref(false)

watch(
  () => feed.search,
  (val) => {
    searchInput.value = val ?? ""
  },
)

let timer: ReturnType<typeof setTimeout> | null = null
watch(searchInput, (val) => {
  if (timer) clearTimeout(timer)
  timer = setTimeout(() => {
    if (val !== feed.search) {
      feed.search = val ?? ""
      feed.applySearch()
    }
  }, 300)
})

onBeforeUnmount(() => {
  if (timer) clearTimeout(timer)
})

const langLabel = computed(() => (props.isRtl ? "English" : "فارسی"))

function onSubmit() {
  if (timer) clearTimeout(timer)
  feed.search = searchInput.value ?? ""
  feed.applySearch()
}

function clearSearch() {
  if (timer) clearTimeout(timer)
  searchInput.value = ""
  feed.search = ""
  feed.applySearch()
}

function isTypingTarget(target: EventTarget | null): boolean {
  const el = target as HTMLElement | null
  if (!el) return false
  const tag = el.tagName
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || el.isContentEditable
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === "/" && !isTypingTarget(e.target) && window.innerWidth >= 640) {
    e.preventDefault()
    searchEl.value?.focus()
  } else if (e.key === "Escape" && searchInput.value) {
    clearSearch()
  }
}

onMounted(() => {
  window.addEventListener("keydown", onKeydown)
})
</script>

<template>
  <header
    class="flex flex-col border-b border-surface-800 bg-surface-900/80 backdrop-blur"
    :dir="isRtl ? 'rtl' : 'ltr'"
  >
    <div class="flex h-16 items-center gap-3 px-3 sm:px-4">
      <!-- Mobile menu -->
      <button
        type="button"
        class="grid h-9 w-9 shrink-0 place-items-center rounded-button text-surface-300 transition-colors hover:bg-surface-800 hover:text-surface-100 md:hidden"
        :aria-label="isRtl ? 'منو' : 'Menu'"
        @click="emit('toggle-mobile')"
      >
        <Icon name="menu" :size="21" />
      </button>

      <!-- Desktop collapse -->
      <button
        type="button"
        class="hidden h-9 w-9 shrink-0 place-items-center rounded-button text-surface-300 transition-colors hover:bg-surface-800 hover:text-surface-100 md:grid"
        :aria-label="isRtl ? 'جمع کردن سایدبار' : 'Collapse sidebar'"
        @click="emit('toggle-sidebar')"
      >
        <Icon name="menu" :size="20" />
      </button>

      <!-- Page title -->
      <div class="min-w-0 flex-1">
        <h1 class="truncate text-base font-semibold text-surface-100">{{ title }}</h1>
        <p v-if="subtitle" class="truncate text-xs text-surface-400">{{ subtitle }}</p>
      </div>

      <!-- Mobile search toggle -->
      <button
        type="button"
        class="grid h-9 w-9 shrink-0 place-items-center rounded-button text-surface-300 transition-colors hover:bg-surface-800 hover:text-surface-100 sm:hidden"
        :aria-label="isRtl ? 'جستجو' : 'Search'"
        :aria-expanded="mobileSearchOpen"
        @click="mobileSearchOpen = !mobileSearchOpen"
      >
        <Icon name="search" :size="20" />
      </button>

      <!-- Search (desktop/tablet) -->
      <div class="relative hidden w-64 shrink-0 sm:block md:w-80 lg:w-96">
        <Icon name="search" :size="17" class="pointer-events-none absolute top-1/2 start-3 -translate-y-1/2 text-surface-400" />
        <input
          ref="searchEl"
          v-model="searchInput"
          type="search"
          role="searchbox"
          :aria-label="isRtl ? 'جستجو در پیام‌ها' : 'Search messages'"
          :placeholder="isRtl ? 'جستجو…' : 'Search messages…'"
          class="w-full rounded-button border border-surface-700 bg-surface-800/60 py-2 pe-9 ps-9 text-sm text-surface-100 placeholder:text-surface-500 focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/40"
          @keyup.enter="onSubmit"
        />
        <button
          v-if="searchInput"
          type="button"
          class="absolute end-2 top-1/2 grid h-6 w-6 -translate-y-1/2 place-items-center rounded text-surface-400 hover:bg-surface-700 hover:text-surface-100"
          :aria-label="isRtl ? 'پاک کردن' : 'Clear'"
          @click="clearSearch"
        >
          <Icon name="close" :size="14" />
        </button>
        <kbd class="pointer-events-none absolute end-8 top-1/2 hidden -translate-y-1/2 rounded border border-surface-700 bg-surface-800 px-1.5 py-0.5 text-[10px] text-surface-500 lg:block">
          /
        </kbd>
      </div>

      <!-- Language toggle -->
      <button
        type="button"
        class="hidden shrink-0 rounded-button border border-surface-700 px-3 py-1.5 text-xs font-medium text-surface-300 transition-colors hover:bg-surface-800 hover:text-surface-100 sm:block"
        :title="isRtl ? 'Switch to English' : 'به فارسی تغییر دهید'"
        @click="emit('toggle-lang')"
      >
        {{ langLabel }}
      </button>

      <!-- Profile -->
      <router-link
        to="/settings"
        class="flex shrink-0 items-center gap-2 rounded-button p-1 transition-colors hover:bg-surface-800"
        :aria-label="isRtl ? 'تنظیمات و پروفایل' : 'Profile and settings'"
      >
        <Avatar :label="auth.user?.username ?? 'U'" size="sm" />
        <span class="hidden max-w-[8rem] truncate text-sm text-surface-200 sm:block">
          {{ auth.user?.username ?? "—" }}
        </span>
      </router-link>
    </div>

    <!-- Mobile search bar -->
    <div v-if="mobileSearchOpen" class="border-t border-surface-800 px-3 py-2 sm:hidden">
      <div class="relative">
        <Icon name="search" :size="17" class="pointer-events-none absolute top-1/2 start-3 -translate-y-1/2 text-surface-400" />
        <input
          v-model="searchInput"
          type="search"
          role="searchbox"
          :aria-label="isRtl ? 'جستجو در پیام‌ها' : 'Search messages'"
          :placeholder="isRtl ? 'جستجو…' : 'Search messages…'"
          class="w-full rounded-button border border-surface-700 bg-surface-800/60 py-2 pe-9 ps-9 text-sm text-surface-100 placeholder:text-surface-500 focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/40"
          @keyup.enter="onSubmit"
        />
        <button
          v-if="searchInput"
          type="button"
          class="absolute end-2 top-1/2 grid h-6 w-6 -translate-y-1/2 place-items-center rounded text-surface-400 hover:bg-surface-700 hover:text-surface-100"
          :aria-label="isRtl ? 'پاک کردن' : 'Clear'"
          @click="clearSearch"
        >
          <Icon name="close" :size="14" />
        </button>
      </div>
    </div>
  </header>
</template>
