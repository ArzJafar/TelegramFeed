<script setup lang="ts">
import { computed, ref } from "vue"
import { useI18n } from "vue-i18n"
import AppearanceDialog from "@/components/AppearanceDialog.vue"
import Icon from "@/components/Icon.vue"
import { useUiStore } from "@/stores/ui"

const emit = defineEmits<{ (e: "menu"): void }>()

const { t } = useI18n()
const ui = useUiStore()
const appearanceOpen = ref(false)

const themeLabel = computed(() =>
  ui.resolvedTheme === "dark" ? t("common.switchToLight") : t("common.switchToDark"),
)
</script>

<template>
  <header class="sh-topbar">
    <button
      class="sh-icon-btn sh-menu-btn"
      type="button"
      :aria-label="t('common.openMenu')"
      @click="emit('menu')"
    >
      <Icon name="menu" :size="20" />
    </button>
    <button
      class="sh-search search"
      type="button"
      :aria-label="t('common.searchPlaceholder')"
      @click="ui.openPalette()"
    >
      <Icon name="search" :size="18" />
      <span>{{ t("common.searchPlaceholder") }}</span>
      <kbd dir="ltr">Ctrl K</kbd>
    </button>
    <span class="sh-topbar-spacer" />
    <button
      class="sh-icon-btn"
      type="button"
      :aria-label="t('common.appearance')"
      :title="t('common.appearance')"
      @click="appearanceOpen = true"
    >
      <Icon name="settings" :size="19" />
    </button>
    <button
      class="sh-icon-btn"
      type="button"
      :aria-label="themeLabel"
      :title="themeLabel"
      @click="ui.toggleTheme()"
    >
      <svg class="ico-sun" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
        <circle cx="12" cy="12" r="4" />
        <path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M19.1 4.9l-1.8 1.8M6.7 17.3l-1.8 1.8" />
      </svg>
      <svg class="ico-moon" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
        <path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z" />
      </svg>
    </button>
    <AppearanceDialog v-model:open="appearanceOpen" />
  </header>
</template>
