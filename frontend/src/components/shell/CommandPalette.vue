<script setup lang="ts">
import { nextTick, onMounted, onUnmounted, ref, watch } from "vue"
import { api, type Post } from "@/api/client"
import { useFeedStore } from "@/stores/feed"
import { useUiStore } from "@/stores/ui"
import { formatRelative } from "@/utils/format"

const emit = defineEmits<{
  (e: "select", result: Result): void
}>()

const ui = useUiStore()
const feed = useFeedStore()
const dialog = ref<HTMLDialogElement | null>(null)
const input = ref<HTMLInputElement | null>(null)
const query = ref("")
const selected = ref(0)
const loading = ref(false)
const channels = ref<Awaited<ReturnType<typeof api.channels>>>([])
const posts = ref<Post[]>([])
const results = ref<Result[]>([])
let searchTimer: ReturnType<typeof setTimeout> | null = null

export interface Result {
  key: string
  type: "post" | "channel"
  title: string
  subtitle: string
  time: string
  post?: Post
  channelId?: number
}

function normalize(value: string): string {
  return value
    .normalize("NFKD")
    .replace(/[\u064B-\u0652]/g, "")
    .replace(/[\u0622\u0623\u0625]/g, "ا")
    .replace(/[\u0649\u064A]/g, "ي")
    .replace(/[\u0629\u0643]/g, "ك")
    .replace(/\u200c/g, "")
    .replace(/\s+/g, " ")
    .trim()
    .toLowerCase()
}

async function loadChannels() {
  try {
    channels.value = await api.channels()
  } catch {
    channels.value = []
  }
}

async function searchPosts(value: string) {
  if (!value.trim()) {
    posts.value = []
    return
  }
  loading.value = true
  try {
    const res = await api.search({ q: value, page_size: 20 })
    posts.value = res.items
  } catch {
    posts.value = []
  } finally {
    loading.value = false
  }
}

function buildResults(): Result[] {
  const q = normalize(query.value)
  const channelResults = channels.value
    .filter((c) => !q || normalize(c.title).includes(q) || (c.username && normalize(c.username).includes(q)))
    .slice(0, 8)
    .map((c) => ({
      key: `ch:${c.id}`,
      type: "channel" as const,
      title: c.title,
      subtitle: c.username ? `@${c.username}` : "کانال",
      time: "",
      channelId: c.id,
    }))

  if (!query.value.trim()) return channelResults

  const postResults = posts.value.slice(0, 10).map((p) => ({
    key: `post:${p.channel_id}:${p.message_id}`,
    type: "post" as const,
    title: p.channel.title,
    subtitle: `${p.content.replace(/\s+/g, " ").slice(0, 38)}${p.content.length > 38 ? "…" : ""}`,
    time: p.sent_at,
    post: p,
  }))

  return [...channelResults, ...postResults]
}

watch([query, channels, posts], () => {
  results.value = buildResults()
  selected.value = 0
})

watch(query, (value) => {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => searchPosts(value), 250)
})

watch(
  () => ui.paletteOpen,
  (open) => {
    if (open) {
      query.value = ""
      selected.value = 0
      nextTick(() => {
        if (dialog.value && !dialog.value.open) dialog.value.showModal()
        input.value?.focus()
      })
    } else {
      dialog.value?.close()
    }
  },
  { immediate: true },
)

function choose(result: Result) {
  if (!result) return
  emit("select", result)
  ui.closePalette()
}

function onKeydown(event: KeyboardEvent) {
  if (!dialog.value?.open) return
  if (event.key === "ArrowDown") {
    event.preventDefault()
    selected.value = Math.min(results.value.length - 1, selected.value + 1)
  } else if (event.key === "ArrowUp") {
    event.preventDefault()
    selected.value = Math.max(0, selected.value - 1)
  } else if (event.key === "Enter") {
    event.preventDefault()
    choose(results.value[selected.value])
  }
}

function onGlobalKeydown(event: KeyboardEvent) {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    event.preventDefault()
    if (ui.paletteOpen) ui.closePalette()
    else ui.openPalette()
  }
}

onMounted(loadChannels)
document.addEventListener("keydown", onGlobalKeydown)
onUnmounted(() => document.removeEventListener("keydown", onGlobalKeydown))
</script>

<template>
  <dialog
    ref="dialog"
    class="pal"
    aria-label="جستجو و پرش"
    @click.self="ui.closePalette"
    @keydown="onKeydown"
    @close="ui.closePalette"
  >
    <input
      ref="input"
      v-model="query"
      type="text"
      placeholder="جستجو یا پرش به کانال…"
      autocomplete="off"
      aria-label="جستجو در پیام‌ها و کانال‌ها"
    />
    <ul v-if="results.length" role="listbox" aria-label="نتایج">
      <li
        v-for="(result, index) in results"
        :key="result.key"
        role="option"
        :aria-selected="index === selected"
        :class="{ sel: index === selected }"
        @mouseenter="selected = index"
        @click="choose(result)"
      >
        <b>{{ result.title }}</b>
        <span>{{ result.subtitle }}</span>
        <small v-if="result.time">{{ formatRelative(result.time) }}</small>
      </li>
    </ul>
    <div v-else class="pal-empty">
      {{ query.trim() ? "نتیجه‌ای پیدا نشد. عبارت دیگری را امتحان کنید." : "برای پرش به کانال، نام آن را بنویسید." }}
    </div>
    <p v-if="loading" class="pal-loading">در حال جستجو…</p>
  </dialog>
</template>