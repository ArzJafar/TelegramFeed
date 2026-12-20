<script setup lang="ts">
import { computed, ref } from "vue"
import { useFeedStore } from "@/stores/feed"
import { useToast } from "@/composables/useToast"
import { formatNumber } from "@/utils/format"
import MediaRecoveryStatus from "@/components/MediaRecoveryStatus.vue"

const feed = useFeedStore()
const { show } = useToast()
const marking = ref(false)

const unread = computed(() => feed.unread)
const eta = computed(() => Math.max(1, Math.round(unread.value * 0.7)))
const maxCount = computed(() => feed.digestChannels.reduce((max, channel) => Math.max(max, channel.count), 0))

async function catchUp() {
  if (!unread.value) {
    show("خوانده‌نشده‌ای نیست")
    return
  }
  try {
    await feed.goOldestUnread()
    show("شروع مرور خوانده‌نشده‌ها")
  } catch {
    show("Couldn't save. Try again", 4000)
  }
}

async function markPage() {
  marking.value = true
  try {
    const count = await feed.markAllLoadedRead()
    show(count > 0 ? `${formatNumber(count)} مورد در این صفحه خوانده شد` : "در این صفحه چیزی برای خواندن نیست")
  } catch {
    show("Couldn't save. Try again", 4000)
  } finally {
    marking.value = false
  }
}
</script>

<template>
  <aside class="panel" aria-label="دسته‌بندی">
    <div class="card">
      <h3>مرور امروز</h3>
      <div class="big">{{ feed.digestLoading ? "…" : formatNumber(unread) }}</div>
      <p>
        {{ feed.digestLoading ? "در حال بارگذاری…" : unread > 0 ? `حدود ${formatNumber(eta)} دقیقه تا به‌روز شدن` : "همه‌چیز را خوانده‌اید" }}
      </p>
      <button v-if="unread > 0" class="go" type="button" @click="catchUp">شروع مرور</button>
      <p v-else class="digest-note">همه‌چیز خوانده شده است</p>
    </div>

    <div class="card">
      <h3>پرتحرک‌ترین کانال‌ها</h3>
      <div v-if="feed.digestChannels.length">
        <div v-for="channel in feed.digestChannels" :key="channel.id" class="act">
          <span>{{ channel.title }}</span>
          <i>
            <b
              :style="{
                width: `${maxCount ? (channel.count / maxCount) * 100 : 0}%`,
                background: channel.color,
              }"
            ></b>
          </i>
          <em>{{ formatNumber(channel.count) }}</em>
        </div>
      </div>
      <p v-else>هنوز فعالیتی نیست.</p>
    </div>

    <div class="card">
      <h3>میانبرها</h3>
      <p>J / K حرکت بین پست‌ها · E خوانده‌شد · B نشان‌کردن · O باز کردن در تلگرام</p>
    </div>

    <div class="card">
      <h3>همه را علامت بزن</h3>
      <div class="set">
        <button type="button" :disabled="marking" @click="markPage">خوانده‌شد</button>
      </div>
      <p class="digest-note">این صفحه را خوانده می‌کند.</p>
    </div>

    <MediaRecoveryStatus />
  </aside>
</template>