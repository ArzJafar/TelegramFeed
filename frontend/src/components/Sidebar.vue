<script setup lang="ts">
import { computed } from "vue"
import { useRouter, useRoute } from "vue-router"
import { useFeedStore } from "@/stores/feed"
import { useAuthStore } from "@/stores/auth"
import Icon from "@/components/Icon.vue"
import Avatar from "@/components/ui/Avatar.vue"

const props = defineProps<{
  collapsed?: boolean
  showCollapse?: boolean
  isRtl?: boolean
}>()

const emit = defineEmits<{ (e: "toggle"): void }>()

const router = useRouter()
const route = useRoute()
const feed = useFeedStore()
const auth = useAuthStore()

const t = (en: string, fa: string) => (props.isRtl ? fa : en)

const items = computed(() => [
  { key: "all", icon: "feed", label: t("All Feeds", "همه فیدها"), action: () => { feed.resetFilters(); router.push({ name: "feed" }) } },
  { key: "unread", icon: "mail", label: t("Unread", "خوانده‌نشده"), action: () => { feed.setReadState(false); router.push({ name: "feed" }) } },
  { key: "bookmarks", icon: "bookmark", label: t("Bookmarks", "نشان‌دارها"), action: () => { feed.setBookmarked(true); router.push({ name: "feed" }) } },
  { key: "channels", icon: "channels", label: t("Channels", "کانال‌ها"), action: () => router.push({ name: "channels" }) },
  { key: "categories", icon: "folder", label: t("Categories", "دسته‌بندی‌ها"), action: () => router.push({ name: "categories" }) },
  { key: "sync", icon: "sync", label: t("Sync", "همگام‌سازی"), action: () => router.push({ name: "sync" }) },
  { key: "settings", icon: "settings", label: t("Settings", "تنظیمات"), action: () => router.push({ name: "settings" }) },
])

const activeKey = computed(() => {
  const n = route.name
  if (n === "channels") return "channels"
  if (n === "categories") return "categories"
  if (n === "sync") return "sync"
  if (n === "settings") return "settings"
  if (n === "feed") {
    if (feed.bookmarked === true) return "bookmarks"
    if (feed.is_read === false) return "unread"
    return "all"
  }
  return ""
})

async function logout() {
  await auth.logout()
  router.push({ name: "login" })
}
</script>

<template>
  <div class="flex h-full flex-col border-e border-surface-800 bg-surface-900" :dir="isRtl ? 'rtl' : 'ltr'">
    <!-- Brand -->
    <div class="flex h-16 shrink-0 items-center gap-2.5 border-b border-surface-800 px-4" :class="collapsed ? 'justify-center px-0' : ''">
      <div class="grid h-9 w-9 shrink-0 place-items-center rounded-button bg-gradient-to-br from-accent to-accent-dark text-lg font-bold text-white shadow-lg shadow-accent/30">
        <Icon name="telegram" :size="22" />
      </div>
      <div v-if="!collapsed" class="min-w-0">
        <div class="truncate text-sm font-semibold text-surface-100">TelegramFeed</div>
        <div class="truncate text-[11px] text-surface-400">{{ t("Your Personal News Stream", "جریان خبر شخصی شما") }}</div>
      </div>
    </div>

    <!-- Navigation -->
    <nav class="flex-1 space-y-1 overflow-y-auto px-2 py-3" :aria-label="t('Main navigation', 'مسنابی اصلی')">
      <button
        v-for="item in items"
        :key="item.key"
        type="button"
        :class="[
          'group flex w-full items-center gap-3 rounded-button px-3 py-2 text-sm transition-colors duration-tf focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent',
          activeKey === item.key
            ? 'bg-accent/15 font-medium text-accent'
            : 'text-surface-300 hover:bg-surface-800 hover:text-surface-100',
          collapsed ? 'justify-center px-0' : '',
        ]"
        :aria-label="item.label"
        :aria-current="activeKey === item.key ? 'page' : undefined"
        @click="item.action"
      >
        <Icon :name="item.icon" :size="19" class="shrink-0" />
        <span v-if="!collapsed" class="truncate">{{ item.label }}</span>
        <span
          v-if="activeKey === item.key && !collapsed"
          class="ms-auto h-1.5 w-1.5 shrink-0 rounded-full bg-accent"
          aria-hidden="true"
        ></span>
      </button>
    </nav>

    <!-- User + collapse -->
    <div class="shrink-0 border-t border-surface-800 p-2">
      <button
        v-if="showCollapse"
        type="button"
        :class="[
          'flex w-full items-center gap-3 rounded-button px-3 py-2 text-sm text-surface-400 transition-colors hover:bg-surface-800 hover:text-surface-100',
          collapsed ? 'justify-center px-0' : '',
        ]"
        :aria-label="collapsed ? t('Expand sidebar', 'باز کردن سایدبار') : t('Collapse sidebar', 'جمع کردن سایدبار')"
        @click="emit('toggle')"
      >
        <Icon name="chevronDown" :size="19" />
        <span v-if="!collapsed">{{ collapsed ? t("Expand", "باد کردن") : t("Collapse", "جمع کردن") }}</span>
      </button>

      <div class="mt-1 flex items-center gap-3 rounded-button px-2 py-2">
        <Avatar :label="auth.user?.username ?? 'U'" size="md" />
        <div v-if="!collapsed" class="min-w-0 flex-1">
          <div class="truncate text-sm font-medium text-surface-100">{{ auth.user?.username ?? "—" }}</div>
          <div class="flex items-center gap-1.5 text-[11px] text-surface-400">
            <span class="rounded bg-surface-800 px-1.5 py-0.5 uppercase tracking-wide">{{ auth.user?.role }}</span>
            <span>{{ t("Premium", "پروکسیمال") }}</span>
          </div>
        </div>
        <button
          type="button"
          :class="[
            'grid h-8 w-8 shrink-0 place-items-center rounded-button text-surface-400 transition-colors hover:bg-surface-800 hover:text-red-400',
            collapsed ? 'justify-center px-0' : '',
          ]"
          :aria-label="t('Log out', 'خروج')"
          @click="logout"
        >
          <Icon name="logout" :size="19" />
        </button>
      </div>
    </div>
  </div>
</template>
