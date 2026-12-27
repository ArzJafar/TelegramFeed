<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from "vue"
import { useI18n } from "vue-i18n"
import { api, type Post } from "@/api/client"
import Icon from "@/components/Icon.vue"
import { useUiStore } from "@/stores/ui"
import { formatRelative } from "@/utils/format"
import { derivePostContent } from "@/utils/postContent"

const emit = defineEmits<{
  (e: "select", result: Result): void
}>()

export interface Result {
  key: string
  type: "post" | "channel"
  title: string
  subtitle: string
  time: string
  post?: Post
  channelId?: number
}

const { t } = useI18n()
const ui = useUiStore()
const dialog = ref<HTMLDialogElement | null>(null)
const input = ref<HTMLInputElement | null>(null)
const query = ref("")
const selected = ref(0)
const loading = ref(false)
const channels = ref<Awaited<ReturnType<typeof api.channels>>>([])
const posts = ref<Post[]>([])
let searchTimer: ReturnType<typeof setTimeout> | null = null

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

function previewFor(post: Post): string {
  const preview = derivePostContent(post.content).previewText || post.content_preview || ""
  const clean = preview.replace(/\s+/g, " ").trim()
  return clean.length > 44 ? `${clean.slice(0, 44)}…` : clean
}

const results = computed<Result[]>(() => {
  const q = normalize(query.value)
  const channelResults = channels.value
    .filter((c) => !q || normalize(c.title).includes(q) || (c.username && normalize(c.username).includes(q)))
    .slice(0, 8)
    .map((c) => ({
      key: `ch:${c.id}`,
      type: "channel" as const,
      title: c.title,
      subtitle: c.username ? `@${c.username}` : "",
      time: "",
      channelId: c.id,
    }))

  if (!query.value.trim()) return channelResults

  const postResults = posts.value.slice(0, 10).map((p) => ({
    key: `post:${p.channel_id}:${p.message_id}`,
    type: "post" as const,
    title: p.channel.title,
    subtitle: previewFor(p),
    time: p.sent_at,
    post: p,
  }))

  return [...channelResults, ...postResults]
})

watch(query, (value) => {
  selected.value = 0
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => searchPosts(value), 250)
})

watch(results, () => {
  selected.value = 0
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

function choose(result: Result | undefined) {
  if (!result) return
  emit("select", result)
  ui.closePalette()
}

function onKeydown(event: KeyboardEvent) {
  if (!dialog.value?.open) return
  if (event.key === "ArrowDown") {
    event.preventDefault()
    if (!results.value.length) return
    selected.value = (selected.value + 1) % results.value.length
  } else if (event.key === "ArrowUp") {
    event.preventDefault()
    if (!results.value.length) return
    selected.value = (selected.value - 1 + results.value.length) % results.value.length
  } else if (event.key === "Enter") {
    event.preventDefault()
    choose(results.value[selected.value])
  }
}

function onGlobalKeydown(event: KeyboardEvent) {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    const target = event.target as HTMLElement | null
    if (target?.closest("input, textarea, [contenteditable='true']")) return
    event.preventDefault()
    if (ui.paletteOpen) ui.closePalette()
    else ui.openPalette()
  }
}

onMounted(() => {
  void loadChannels()
  document.addEventListener("keydown", onGlobalKeydown)
})
onUnmounted(() => {
  document.removeEventListener("keydown", onGlobalKeydown)
  if (searchTimer) clearTimeout(searchTimer)
})
</script>

<template>
  <dialog
    ref="dialog"
    class="sh-pal"
    :aria-label="t('common.searchTitle')"
    @click.self="ui.closePalette()"
    @keydown="onKeydown"
    @close="ui.closePalette()"
  >
    <div class="sh-pal-head">
      <Icon name="search" :size="20" />
      <input
        ref="input"
        v-model="query"
        type="text"
        :placeholder="t('common.searchPlaceholder')"
        :aria-label="t('common.searchPlaceholderLong')"
        autocomplete="off"
        spellcheck="false"
      />
      <kbd dir="ltr">Esc</kbd>
    </div>
    <ul v-if="results.length" class="sh-pal-list" role="listbox" :aria-label="t('common.searchResults')">
      <li
        v-for="(result, index) in results"
        :key="result.key"
        role="option"
        :aria-selected="index === selected"
        class="sh-pal-item"
        :class="{ 'is-selected': index === selected }"
        @mouseenter="selected = index"
        @click="choose(result)"
      >
        <span class="sh-pal-icon" aria-hidden="true">
          <Icon :name="result.type === 'channel' ? 'channels' : 'mail'" :size="17" />
        </span>
        <span class="sh-pal-main">
          <b dir="auto">{{ result.title }}</b>
          <small v-if="result.type === 'post' && result.subtitle" dir="auto">{{ result.subtitle }}</small>
          <small v-else-if="result.type === 'channel'">{{ result.subtitle || t("common.searchChannelLabel") }}</small>
        </span>
        <small v-if="result.time" class="sh-pal-time">{{ formatRelative(result.time, ui.locale) }}</small>
      </li>
    </ul>
    <div v-else class="sh-pal-empty">
      {{ query.trim() ? t("common.searchEmpty") : t("common.searchHint") }}
    </div>
    <p v-if="loading" class="sh-pal-loading" aria-busy="true">{{ t("common.searchLoading") }}</p>
  </dialog>
</template>
