<script setup lang="ts">
import { computed, onMounted, watch } from "vue"
import { useRouter } from "vue-router"
import AppRail from "@/components/shell/AppRail.vue"
import CommandPalette, { type Result } from "@/components/shell/CommandPalette.vue"
import DigestPanel from "@/components/shell/DigestPanel.vue"
import MobileTabBar from "@/components/shell/MobileTabBar.vue"
import Toast from "@/components/shell/Toast.vue"
import TopBar from "@/components/shell/TopBar.vue"
import { useAuthStore } from "@/stores/auth"
import { useFeedStore } from "@/stores/feed"

const auth = useAuthStore()
const feed = useFeedStore()
const router = useRouter()

const shell = computed(() => auth.initialized && auth.isAuthenticated)

onMounted(() => {
  feed.loadDigest()
})

watch(
  () => auth.isAuthenticated,
  (value) => {
    if (value) feed.loadDigest()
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
  <div v-if="!auth.initialized" class="boot" aria-busy="true" />
  <div v-else-if="shell" class="shell">
    <AppRail />
    <main>
      <TopBar />
      <RouterView />
    </main>
    <DigestPanel />
    <MobileTabBar />
    <CommandPalette @select="handleSelect" />
    <Toast />
  </div>
  <div v-else class="guest">
    <RouterView />
  </div>
</template>