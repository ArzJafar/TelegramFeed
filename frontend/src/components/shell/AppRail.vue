<script setup lang="ts">
import { computed } from "vue"
import { RouterLink } from "vue-router"
import { useFeedStore } from "@/stores/feed"
import { formatNumber } from "@/utils/format"

const feed = useFeedStore()
const unread = computed(() => feed.unread)
const badge = computed(() => (unread.value > 99 ? "99+" : formatNumber(unread.value)))

const items = [
  { to: { name: "feed" }, label: "خوراک", path: "M4 6h16M4 12h16M4 18h10", badge: true },
  { to: { name: "feed", query: { filter: "bm" } }, label: "نشان‌شده‌ها", path: "M6 4h12v17l-6-4-6 4z", badge: false },
  { to: { name: "channels" }, label: "کانال‌ها", path: "M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM6.3 6.3a8 8 0 0 0 0 11.4M17.7 6.3a8 8 0 0 1 0 11.4", badge: false },
  { to: { name: "categories" }, label: "دسته‌ها", path: "M3 7h7l2 2h9v10H3z", badge: false },
  { to: { name: "sync" }, label: "همگام‌سازی", path: "M20 11a8 8 0 0 0-14-4M4 13a8 8 0 0 0 14 4M5 3v4h4M19 21v-4h-4", badge: false },
]
</script>

<template>
  <nav class="rail" aria-label="ناوبری">
    <div class="logo">tf</div>

    <RouterLink
      v-for="item in items"
      :key="item.label"
      :to="item.to"
      class="nav"
      active-class="on"
      :aria-label="item.label"
      :title="item.label"
    >
      <svg viewBox="0 0 24 24" aria-hidden="true"><path :d="item.path" /></svg>
      <b v-if="unread > 0" id="navUn">{{ badge }}</b>
    </RouterLink>

    <div class="spacer"></div>

    <RouterLink
      :to="{ name: 'settings' }"
      class="nav"
      active-class="on"
      aria-label="تنظیمات"
      title="تنظیمات"
    >
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 12a7 7 0 0 0-.1-1.2l2-1.5-2-3.4-2.3 1a7 7 0 0 0-2-1.2L14 3h-4l-.6 2.7a7 7 0 0 0-2 1.2l-2.3-1-2 3.4 2 1.5A7 7 0 0 0 5 12c0 .4 0 .8.1 1.2l-2 1.5 2 3.4 2.3-1a7 7 0 0 0 2 1.2L10 21h4l.6-2.7a7 7 0 0 0 2-1.2l2.3 1 2-3.4-2-1.5c.1-.4.1-.8.1-1.2z" /></svg>
    </RouterLink>
  </nav>
</template>