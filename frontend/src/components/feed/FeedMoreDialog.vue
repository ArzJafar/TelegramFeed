<script setup lang="ts">
import { useI18n } from "vue-i18n"
import { RouterLink } from "vue-router"
import BaseDialog from "@/components/base/BaseDialog.vue"
import Icon from "@/components/Icon.vue"
import ShortcutHints from "@/components/ShortcutHints.vue"
import { useUiStore } from "@/stores/ui"

defineProps<{ open: boolean; canReview?: boolean }>()
const emit = defineEmits<{
  (e: "update:open", value: boolean): void
  (e: "start-review"): void
  (e: "mark-all-read"): void
  (e: "appearance"): void
}>()

const { t } = useI18n()
const ui = useUiStore()

function close() {
  emit("update:open", false)
}

function startReview() {
  close()
  emit("start-review")
}

function markAll() {
  close()
  emit("mark-all-read")
}

function openAppearance() {
  close()
  emit("appearance")
}
</script>

<template>
  <BaseDialog
    :open="open"
    :title="t('common.more')"
    :description="t('common.moreHint')"
    size="sm"
    @update:open="emit('update:open', $event)"
  >
    <div class="tf-more-actions">
      <button
        type="button"
        class="tf-btn tf-btn--primary"
        :disabled="canReview === false"
        @click="startReview"
      >
        <Icon name="feed" :size="16" />
        {{ t("common.startReview") }}
      </button>
      <button
        type="button"
        class="tf-btn"
        :disabled="canReview === false"
        @click="markAll"
      >
        <Icon name="check" :size="16" />
        {{ t("common.markAllRead") }}
      </button>
      <button type="button" class="tf-btn" @click="openAppearance">
        <Icon name="settings" :size="16" />
        {{ t("common.appearance") }}
      </button>
      <button type="button" class="tf-btn" @click="ui.toggleTheme()">
        <svg class="ico-sun" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          <circle cx="12" cy="12" r="4" />
          <path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M19.1 4.9l-1.8 1.8M6.7 17.3l-1.8 1.8" />
        </svg>
        <svg class="ico-moon" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          <path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z" />
        </svg>
        {{ ui.resolvedTheme === "dark" ? t("common.light") : t("common.dark") }}
      </button>
    </div>

    <nav class="tf-more-links" :aria-label="t('nav.primary')">
      <RouterLink :to="{ name: 'channels' }" @click="close">
        <Icon name="channels" :size="16" /> {{ t("nav.channels") }}
      </RouterLink>
      <RouterLink :to="{ name: 'categories' }" @click="close">
        <Icon name="folder" :size="16" /> {{ t("nav.categories") }}
      </RouterLink>
      <RouterLink :to="{ name: 'sync' }" @click="close">
        <Icon name="sync" :size="16" /> {{ t("nav.sync") }}
      </RouterLink>
      <RouterLink :to="{ name: 'settings' }" @click="close">
        <Icon name="settings" :size="16" /> {{ t("nav.settings") }}
      </RouterLink>
      <RouterLink :to="{ name: 'telegram-setup' }" @click="close">
        <Icon name="telegram" :size="16" /> {{ t("nav.telegramSetup") }}
      </RouterLink>
    </nav>

    <div class="tf-more-keys">
      <ShortcutHints compact />
    </div>
  </BaseDialog>
</template>
