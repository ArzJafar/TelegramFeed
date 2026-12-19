<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue"
import { useRoute } from "vue-router"
import { useAuthStore } from "@/stores/auth"
import { useFeedStore } from "@/stores/feed"
import { useToastStore } from "@/stores/toast"
import Sidebar from "@/components/Sidebar.vue"
import TopBar from "@/components/TopBar.vue"

const route = useRoute()
const auth = useAuthStore()
const feed = useFeedStore()
const toast = useToastStore()

const sidebarCollapsed = ref(false)
const mobileMenuOpen = ref(false)
const stored = typeof localStorage !== "undefined" ? localStorage.getItem("tf-lang") : null
const lang = ref<"en" | "fa">((stored === "en" || stored === "fa") ? stored : "en")

const isRtl = computed(() => lang.value === "fa")

const TITLES: Record<string, [string, string]> = {
  feed: ["All Feeds", "همه فیدها"],
  channels: ["Channels", "کانال‌ها"],
  categories: ["Categories", "دسته‌بندی‌ها"],
  sync: ["Sync", "همگام‌سازی"],
  settings: ["Settings", "تنظیمات"],
}
const pageTitle = computed(() => {
  const [en, fa] = TITLES[String(route.name)] ?? ["TelegramFeed", "TelegramFeed"]
  return isRtl.value ? fa : en
})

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

watch(
  () => route.fullPath,
  () => {
    mobileMenuOpen.value = false
  },
)

onMounted(() => {
  setLang(lang.value)
})
</script>

<template>
  <div class="flex h-screen overflow-hidden bg-surface-950 text-surface-100" :dir="isRtl ? 'rtl' : 'ltr'">
    <a
      href="#main-content"
      class="sr-only focus:not-sr-only focus:absolute focus:start-4 focus:top-4 focus:z-50 focus:rounded-button focus:bg-accent focus:px-4 focus:py-2 focus:text-sm focus:text-white"
    >
      Skip to content
    </a>

    <!-- Mobile overlay -->
    <div
      v-if="mobileMenuOpen"
      class="fixed inset-0 z-40 bg-black/60 backdrop-blur-sm md:hidden"
      @click="mobileMenuOpen = false"
    ></div>

    <!-- Desktop sidebar -->
    <aside
      class="hidden shrink-0 border-e border-surface-800 bg-surface-900 transition-[width] duration-base ease-tf md:block"
      :class="sidebarCollapsed ? 'w-[72px]' : 'w-[260px]'"
    >
      <Sidebar
        :collapsed="sidebarCollapsed"
        :show-collapse="true"
        :is-rtl="isRtl"
        @toggle="sidebarCollapsed = !sidebarCollapsed"
      />
    </aside>

    <!-- Mobile drawer -->
    <aside
      v-if="mobileMenuOpen"
      class="fixed inset-y-0 start-0 z-50 w-[280px] shadow-2xl md:hidden"
      :class="isRtl ? 'end-0' : 'start-0'"
    >
      <Sidebar :collapsed="false" :show-collapse="false" :is-rtl="isRtl" />
    </aside>

    <!-- Main column -->
    <div class="flex min-w-0 flex-1 flex-col">
      <TopBar
        :is-rtl="isRtl"
        :title="pageTitle"
        @toggle-mobile="mobileMenuOpen = !mobileMenuOpen"
        @toggle-sidebar="sidebarCollapsed = !sidebarCollapsed"
        @toggle-lang="setLang(isRtl ? 'en' : 'fa')"
      />

      <main id="main-content" class="min-h-0 flex-1 overflow-y-auto">
        <router-view v-slot="{ Component }">
          <transition name="page" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </main>
    </div>

    <!-- Toast notifications -->
    <div class="pointer-events-none fixed bottom-4 end-4 z-50 flex flex-col gap-2" dir="ltr">
      <div
        v-for="t in toast.toasts"
        :key="t.id"
        class="pointer-events-auto min-w-[220px] rounded-button border px-4 py-2 text-sm shadow-xl"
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

<style scoped>
.page-enter-active,
.page-leave-active {
  transition: opacity duration-base, transform duration-base;
}
.page-enter-from {
  opacity: 0;
  transform: translateY(4px);
}
.page-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}
</style>
