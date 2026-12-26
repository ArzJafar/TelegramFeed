<script setup lang="ts">
import { computed } from "vue"
import { RouterLink } from "vue-router"
import { useI18n } from "vue-i18n"
import Icon from "@/components/Icon.vue"
import { useFeedStore } from "@/stores/feed"
import { useUiStore } from "@/stores/ui"
import { formatNumber } from "@/utils/format"

defineProps<{ open?: boolean }>()
const emit = defineEmits<{ (e: "close"): void }>()

const { t } = useI18n()
const feed = useFeedStore()
const ui = useUiStore()

const items = computed(() => [
  { name: "feed", label: t("nav.feed"), icon: "feed", badge: true },
  { name: "channels", label: t("nav.channels"), icon: "channels", badge: false },
  { name: "categories", label: t("nav.categories"), icon: "folder", badge: false },
  { name: "sync", label: t("nav.sync"), icon: "sync", badge: false },
  { name: "telegram-setup", label: t("nav.telegramSetup"), icon: "telegram", badge: false },
])

const unread = computed(() => feed.unread)
const badge = computed(() => (unread.value > 99 ? "99+" : formatNumber(unread.value, ui.locale)))
const brandMark = computed(() => (ui.locale === "fa" ? "ت" : "T"))
const tagline = computed(() => (ui.style === "b" ? t("common.taglineFront") : t("common.tagline")))
const themeLabel = computed(() =>
  ui.resolvedTheme === "dark" ? t("common.light") : t("common.dark"),
)
</script>

<template>
  <aside class="sh-rail" :class="{ 'is-open': open }" :aria-label="t('nav.primary')">
    <div class="sh-rail-head">
      <RouterLink :to="{ name: 'feed' }" class="sh-brand" @click="emit('close')">
        <span class="sh-brand-mark" aria-hidden="true">{{ brandMark }}</span>
        <span class="sh-brand-text">
          <span class="sh-brand-name">{{ t("common.appName") }}</span>
          <small class="sh-brand-sub">{{ tagline }}</small>
        </span>
      </RouterLink>
      <button
        class="sh-icon-btn sh-rail-close"
        type="button"
        :aria-label="t('common.closeMenu')"
        @click="emit('close')"
      >
        <Icon name="close" :size="19" />
      </button>
    </div>

    <nav class="sh-nav" :aria-label="t('nav.primary')">
      <RouterLink
        v-for="item in items"
        :key="item.name"
        :to="{ name: item.name }"
        class="sh-nav-link"
        active-class="is-active"
        :title="item.label"
        @click="emit('close')"
      >
        <Icon :name="item.icon" :size="18" />
        <span class="sh-nav-label">{{ item.label }}</span>
        <b v-if="item.badge && unread > 0" class="sh-nav-badge">{{ badge }}</b>
      </RouterLink>
    </nav>

    <RouterLink
      :to="{ name: 'settings' }"
      class="sh-nav-link sh-nav-settings"
      active-class="is-active"
      :title="t('nav.settings')"
      @click="emit('close')"
    >
      <Icon name="settings" :size="18" />
      <span class="sh-nav-label">{{ t("nav.settings") }}</span>
    </RouterLink>

    <div class="sh-rail-foot">
      <button
        type="button"
        class="sh-foot-btn"
        :aria-label="themeLabel"
        :title="themeLabel"
        @click="ui.toggleTheme()"
      >
        <svg class="ico-sun" viewBox="0 0 24 24" width="17" height="17" aria-hidden="true">
          <circle cx="12" cy="12" r="4" />
          <path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M19.1 4.9l-1.8 1.8M6.7 17.3l-1.8 1.8" />
        </svg>
        <svg class="ico-moon" viewBox="0 0 24 24" width="17" height="17" aria-hidden="true">
          <path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z" />
        </svg>
        <span>{{ themeLabel }}</span>
      </button>
      <button
        type="button"
        class="sh-foot-btn sh-lang-btn"
        :aria-label="t('common.switchLanguage')"
        :title="t('common.switchLanguage')"
        @click="ui.toggleDir()"
      >
        <span aria-hidden="true">{{ ui.locale === "fa" ? "EN" : "فا" }}</span>
      </button>
    </div>
  </aside>
</template>
