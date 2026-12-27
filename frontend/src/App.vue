<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue"
import { useRoute, useRouter } from "vue-router"
import { useI18n } from "vue-i18n"
import { ConfigProvider } from "reka-ui"
import AppRail from "@/components/shell/AppRail.vue"
import CommandPalette, { type Result } from "@/components/shell/CommandPalette.vue"
import DigestPanel from "@/components/shell/DigestPanel.vue"
import MobileTabBar from "@/components/shell/MobileTabBar.vue"
import Toast from "@/components/shell/Toast.vue"
import TopBar from "@/components/shell/TopBar.vue"
import { useAuthStore } from "@/stores/auth"
import { useFeedStore } from "@/stores/feed"
import { useUiStore } from "@/stores/ui"

const { t } = useI18n()
const auth = useAuthStore()
const feed = useFeedStore()
const ui = useUiStore()
const route = useRoute()
const router = useRouter()
const railOpen = ref(false)

const shell = computed(() => auth.initialized && auth.isAuthenticated)
const bare = computed(() => Boolean(route.meta.bare))
const fullscreen = computed(() => Boolean(route.meta.fullscreen))

onMounted(() => {
  if (auth.isAuthenticated) feed.loadDigest()
})

watch(
  () => auth.isAuthenticated,
  (value) => {
    if (value) feed.loadDigest()
  },
)

watch(
  () => route.fullPath,
  () => {
    railOpen.value = false
  },
)

async function handleSelect(result: Result) {
  if (result.type === "channel") {
    await router.push({ name: "feed", query: { channel: String(result.channelId) } })
    return
  }
  const post = result.post
  if (!post) return
  await router.push({
    name: "feed",
    query: { channel: String(post.channel_id) },
  })
  feed.pendingPostKey = `${post.channel_id}:${post.message_id}`
}
</script>

<template>
  <ConfigProvider :locale="ui.locale" :dir="ui.dir">
    <div v-if="!auth.initialized" class="boot" aria-busy="true" />
    <div v-else-if="shell && fullscreen" class="app-fullscreen">
      <RouterView />
      <CommandPalette @select="handleSelect" />
      <Toast />
    </div>
    <div v-else-if="shell && bare" class="bare-shell">
      <RouterView />
    </div>
    <div v-else-if="shell" class="app-shell" :class="{ 'is-rail-open': railOpen }">
      <a class="sh-skip" href="#sh-content">{{ t("common.skipToContent") }}</a>
      <AppRail :open="railOpen" @close="railOpen = false" />
      <div class="sh-scrim" aria-hidden="true" @click="railOpen = false" />
      <div class="sh-main">
        <TopBar @menu="railOpen = !railOpen" />
        <main id="sh-content" class="sh-content" tabindex="-1">
          <RouterView />
        </main>
      </div>
      <DigestPanel />
      <MobileTabBar />
      <CommandPalette @select="handleSelect" />
      <Toast />
    </div>
    <div v-else class="guest">
      <RouterView />
    </div>
  </ConfigProvider>
</template>
