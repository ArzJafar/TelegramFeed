<script setup lang="ts">
import { computed, ref } from "vue"
import { useI18n } from "vue-i18n"
import MediaRecoveryStatus from "@/components/MediaRecoveryStatus.vue"
import ShortcutHints from "@/components/ShortcutHints.vue"
import { useToast } from "@/composables/useToast"
import { useFeedStore } from "@/stores/feed"
import { useUiStore } from "@/stores/ui"
import { formatNumber } from "@/utils/format"

const { t } = useI18n()
const ui = useUiStore()
const feed = useFeedStore()
const { show } = useToast()
const marking = ref(false)

const unread = computed(() => feed.unread)
const eta = computed(() => Math.max(1, Math.round(unread.value * 0.7)))
const maxCount = computed(() => feed.digestChannels.reduce((max, channel) => Math.max(max, channel.count), 0))

async function catchUp() {
  if (!unread.value) {
    show(t("feed.nothingUnread"))
    return
  }
  try {
    await feed.goOldestUnread()
    show(t("feed.reviewStarted"))
  } catch {
    show(t("feed.saveError"), 4000)
  }
}

async function markPage() {
  marking.value = true
  try {
    const count = await feed.markAllLoadedRead()
    show(
      count > 0
        ? t("feed.pageMarked", { count: formatNumber(count, ui.locale) })
        : t("feed.nothingOnPage"),
    )
  } catch {
    show(t("feed.saveError"), 4000)
  } finally {
    marking.value = false
  }
}
</script>

<template>
  <aside class="sh-panel" :aria-label="t('feed.digestTitle')">
    <section class="sh-card sh-digest-card">
      <h2 class="sh-card-title">{{ t("feed.digestTitle") }}</h2>
      <div class="sh-digest-big">{{ feed.digestLoading ? "…" : formatNumber(unread, ui.locale) }}</div>
      <p class="sh-card-note">
        {{
          feed.digestLoading
            ? t("common.loading")
            : unread > 0
              ? t("feed.digestEta", { count: formatNumber(eta, ui.locale) })
              : t("feed.digestAllRead")
        }}
      </p>
      <button
        type="button"
        class="sh-btn sh-btn-primary sh-btn-block"
        :disabled="unread === 0"
        @click="catchUp"
      >
        {{ t("common.startReview") }}
      </button>
    </section>

    <section class="sh-card">
      <h2 class="sh-card-title">{{ t("feed.mostActive") }}</h2>
      <div v-if="feed.digestChannels.length" class="sh-activity">
        <div v-for="channel in feed.digestChannels" :key="channel.id" class="sh-activity-row">
          <span dir="auto">{{ channel.title }}</span>
          <i>
            <b
              :style="{
                width: `${maxCount ? (channel.count / maxCount) * 100 : 0}%`,
                background: channel.color,
              }"
            ></b>
          </i>
          <em>{{ formatNumber(channel.count, ui.locale) }}</em>
        </div>
      </div>
      <p v-else class="sh-card-note">{{ t("feed.noActivity") }}</p>
    </section>

    <section class="sh-card">
      <h2 class="sh-card-title">{{ t("feed.shortcuts") }}</h2>
      <ShortcutHints class="sh-shortcuts-text" />
    </section>

    <section class="sh-card">
      <h2 class="sh-card-title">{{ t("feed.markAllCard") }}</h2>
      <button
        type="button"
        class="sh-btn sh-btn-block"
        :disabled="marking"
        @click="markPage"
      >
        {{ marking ? t("common.saving") : t("feed.markAll") }}
      </button>
      <p class="sh-card-note">{{ t("feed.markAllHint") }}</p>
    </section>

    <MediaRecoveryStatus />
  </aside>
</template>
