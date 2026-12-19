<script setup lang="ts">
import { computed, onMounted, ref } from "vue"
import { useRouter } from "vue-router"
import { useAuthStore } from "@/stores/auth"
import { useFeedStore } from "@/stores/feed"
import { useToastStore } from "@/stores/toast"

const router = useRouter()
const auth = useAuthStore()
const feed = useFeedStore()
const toast = useToastStore()

const navOpen = ref(true)
const stored = typeof localStorage !== "undefined" ? localStorage.getItem("tf-lang") : null
const lang = ref<"en" | "fa">((stored === "en" || stored === "fa") ? stored : "en")
let searchTimer: ReturnType<typeof setTimeout> | null = null

const isRtl = computed(() => lang.value === "fa")
const dir = computed(() => (isRtl.value ? "rtl" : "ltr"))
const langLabel = computed(() => (isRtl.value ? "English" : "فارسی"))

const navItems = [
  { name: "feed", label: "All Feeds", labelFa: "همه فیدها", icon: "📰" },
  { name: "channels", label: "Manage Channels", labelFa: "مدیریت کانال‌ها", icon: "⚙️" },
  { name: "categories", label: "Categories", labelFa: "دسته‌بندی‌ها", icon: "🗂️" },
  { name: "sync", label: "Sync", labelFa: "همگام‌سازی", icon: "🔄" },
  { name: "settings", label: "Settings", labelFa: "تنظیمات", icon: "🔧" },
]

function setLang(next: "en" | "fa") {
  lang.value = next
  if (typeof document !== "undefined") {
    document.documentElement.lang = next === "fa" ? "fa" : "en"
    document.documentElement.dir = next === "fa" ? "rtl" : "ltr"
  }
  if (typeof localStorage !== "undefined") {
    localStorage.setItem("tf-lang", next)
  }
}

function go(name: string) {
  router.push({ name })
}

function applySearchDebounced() {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => feed.applySearch(), 300)
}

onMounted(() => {
  setLang(lang.value)
})
</script>

<template>
  <div class="flex h-screen overflow-hidden bg-surface-950 text-surface-100">
    <!-- Sidebar -->
    <aside
      :class="navOpen ? 'w-64' : 'w-16'"
      class="flex flex-col border-e border-surface-800 bg-surface-900 transition-all duration-200"
      :dir="dir"
    >
      <div class="flex items-center gap-2 px-4 py-4">
        <div class="grid h-8 w-8 place-items-center rounded-lg bg-accent font-bold text-white">T</div>
        <div v-if="navOpen" class="min-w-0">
          <div class="truncate text-sm font-semibold">TelegramFeed</div>
          <div class="truncate text-xs text-surface-400">Your Personal News Stream</div>
        </div>
      </div>

      <nav class="flex-1 space-y-1 px-2" :dir="dir">
        <button
          v-for="item in navItems"
          :key="item.name"
          @click="go(item.name)"
          class="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm hover:bg-surface-800 text-start"
          :aria-label="(isRtl ? item.labelFa : item.label)"
        >
          <span class="text-base" aria-hidden="true">{{ item.icon }}</span>
          <span v-if="navOpen">{{ isRtl ? item.labelFa : item.label }}</span>
        </button>
      </nav>

      <div class="border-t border-surface-800 p-2">
        <button
          @click="navOpen = !navOpen"
          class="w-full rounded-lg px-3 py-2 text-left text-sm text-surface-300 hover:bg-surface-800"
        >
          {{ navOpen ? (isRtl ? "»" : "«") : (isRtl ? "«" : "»") }}
        </button>
      </div>
    </aside>

    <!-- Main column -->
    <div class="flex min-w-0 flex-1 flex-col">
      <!-- Top bar -->
      <header class="flex items-center justify-between gap-4 border-b border-surface-800 bg-surface-900 px-4 py-3">
        <div class="flex items-center gap-3">
          <input
            v-model="feed.search"
            @input="applySearchDebounced"
            @keyup.enter="feed.applySearch"
            type="search"
            placeholder="Search messages…"
            class="w-64 rounded-lg border border-surface-700 bg-surface-800 px-3 py-1.5 text-sm placeholder:text-surface-500"
          />
          <button
            v-if="feed.search"
            @click="feed.applySearch"
            class="rounded-lg bg-accent px-3 py-1.5 text-sm text-white"
          >
            Search
          </button>
        </div>
        <div class="flex items-center gap-2">
          <button
            @click="setLang(isRtl ? 'en' : 'fa')"
            class="rounded-lg border border-surface-700 px-3 py-1.5 text-sm hover:bg-surface-800"
            :title="isRtl ? 'Switch to English' : 'بدون تغییر به فارسی'"
          >
            {{ langLabel }}
          </button>
          <div v-if="auth.user" class="text-sm">
            <span class="text-surface-300">{{ auth.user.username }}</span>
            <span class="ms-2 rounded bg-surface-800 px-2 py-0.5 text-xs text-surface-300">{{ auth.user.role }}</span>
          </div>
          <button
            @click="auth.logout()"
            class="rounded-lg border border-surface-700 px-3 py-1.5 text-sm hover:bg-surface-800"
          >
            Logout
          </button>
        </div>
      </header>

      <!-- Page -->
      <main class="min-h-0 flex-1 overflow-y-auto">
        <router-view />
      </main>
    </div>

    <!-- Toast notifications -->
    <div class="pointer-events-none fixed bottom-4 end-4 z-50 flex flex-col gap-2" dir="ltr">
      <div
        v-for="t in toast.toasts"
        :key="t.id"
        class="pointer-events-auto min-w-[220px] rounded-lg border px-4 py-2 text-sm shadow-lg"
        :class="{
          'border-green-500/40 bg-green-900/90 text-green-100': t.type === 'success',
          'border-red-500/40 bg-red-900/90 text-red-100': t.type === 'error',
          'border-surface-600 bg-surface-800 text-surface-100': t.type === 'info',
        }"
        role="status"
        aria-live="polite"
      >
        {{ t.message }}
      </div>
    </div>
  </div>
</template>
