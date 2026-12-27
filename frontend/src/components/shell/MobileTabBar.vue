<script setup lang="ts">
import { computed } from "vue"
import { RouterLink, useRoute } from "vue-router"
import { useI18n } from "vue-i18n"
import Icon from "@/components/Icon.vue"

const { t } = useI18n()
const route = useRoute()

const items = computed(() => [
  { key: "feed", to: { name: "feed" }, label: t("nav.feed"), icon: "feed" },
  { key: "bookmarks", to: { name: "feed", query: { filter: "bm" } }, label: t("nav.bookmarks"), icon: "bookmark" },
  { key: "channels", to: { name: "channels" }, label: t("nav.channels"), icon: "channels" },
  { key: "settings", to: { name: "settings" }, label: t("nav.settings"), icon: "settings" },
])

function isActive(key: string): boolean {
  if (key === "feed") {
    return route.name === "feed" && route.query.filter !== "bm" && route.query.filter !== "unread"
  }
  if (key === "bookmarks") {
    return route.name === "feed" && route.query.filter === "bm"
  }
  if (key === "channels") return route.name === "channels"
  if (key === "settings") return route.name === "settings"
  return false
}
</script>

<template>
  <nav class="sh-tabbar" :aria-label="t('nav.mobile')">
    <RouterLink
      v-for="item in items"
      :key="item.key"
      :to="item.to"
      class="sh-tab"
      :class="{ 'is-active': isActive(item.key) }"
      :aria-label="item.label"
      :aria-current="isActive(item.key) ? 'page' : undefined"
    >
      <Icon :name="item.icon" :size="20" />
      <span>{{ item.label }}</span>
    </RouterLink>
  </nav>
</template>
