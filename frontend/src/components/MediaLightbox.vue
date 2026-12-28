<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue"
import Icon from "@/components/Icon.vue"

export interface MediaLightboxItem {
  src: string
  alt: string
  title?: string
  type?: string
}

export interface MediaLightboxLabels {
  title: string
  previous: string
  next: string
  close: string
  unable: string
  loading: string
}

const DEFAULT_LABELS: MediaLightboxLabels = {
  title: "Media preview",
  previous: "Previous image",
  next: "Next image",
  close: "Close preview",
  unable: "Unable to load media",
  loading: "Loading…",
}

const props = withDefaults(
  defineProps<{
    open: boolean
    items: MediaLightboxItem[]
    index: number
    labels?: Partial<MediaLightboxLabels>
    locale?: string
  }>(),
  { locale: "en" },
)

const emit = defineEmits<{
  (e: "update:open", value: boolean): void
  (e: "close"): void
  (e: "error", src: string): void
}>()

const root = ref<HTMLElement | null>(null)
const closeBtn = ref<HTMLButtonElement | null>(null)
const current = ref<number>(props.index)
const loading = ref(false)
const errorSrc = ref<string | null>(null)
let previousFocus: HTMLElement | null = null
let previousOverflow = ""
let scrollLocked = false
let wasOpen = false

const labels = computed<MediaLightboxLabels>(() => ({ ...DEFAULT_LABELS, ...(props.labels || {}) }))
const currentItem = computed(() => props.items[current.value])
const hasPrev = computed(() => current.value > 0)
const hasNext = computed(() => current.value < props.items.length - 1)

function formatIndex(value: number): string {
  try {
    return new Intl.NumberFormat(props.locale === "fa" ? "fa-IR" : "en-US").format(value)
  } catch {
    return String(value)
  }
}

const dialogLabel = computed(() => {
  const currentNum = formatIndex(current.value + 1)
  const totalNum = formatIndex(props.items.length)
  const raw = labels.value.title
  if (raw.includes("{current}") || raw.includes("{total}")) {
    return raw.replace("{current}", currentNum).replace("{total}", totalNum)
  }
  return raw ? `${raw} — ${currentNum} / ${totalNum}` : `${currentNum} / ${totalNum}`
})

function close() {
  emit("update:open", false)
  emit("close")
}

function lockScroll() {
  if (typeof document === "undefined" || scrollLocked) return
  const rootEl = document.documentElement
  previousOverflow = rootEl.style.overflow
  rootEl.style.overflow = "hidden"
  scrollLocked = true
}

function unlockScroll() {
  if (typeof document === "undefined" || !scrollLocked) return
  document.documentElement.style.overflow = previousOverflow
  scrollLocked = false
}

function resetLoading() {
  errorSrc.value = null
  loading.value = true
}

function prev() {
  if (!hasPrev.value) return
  current.value -= 1
  resetLoading()
}

function next() {
  if (!hasNext.value) return
  current.value += 1
  resetLoading()
}

function handleImgError() {
  errorSrc.value = currentItem.value?.src ?? null
  loading.value = false
  emit("error", errorSrc.value ?? "")
}

function handleImgLoad() {
  loading.value = false
}

function focusables(): HTMLElement[] {
  if (!root.value) return []
  return Array.from(
    root.value.querySelectorAll<HTMLElement>(
      'button:not([disabled]), a[href], video[controls], [tabindex]:not([tabindex="-1"])',
    ),
  ).filter((el) => el.getClientRects().length > 0 && getComputedStyle(el).visibility !== "hidden")
}

function trapTab(event: KeyboardEvent) {
  const items = focusables()
  if (!items.length) {
    event.preventDefault()
    root.value?.focus()
    return
  }
  const first = items[0]
  const last = items[items.length - 1]
  const active = document.activeElement as HTMLElement | null
  if (!active || !root.value?.contains(active)) {
    event.preventDefault()
    first.focus()
  } else if (event.shiftKey && active === first) {
    event.preventDefault()
    last.focus()
  } else if (!event.shiftKey && active === last) {
    event.preventDefault()
    first.focus()
  }
}

function onKeydown(e: KeyboardEvent) {
  if (!props.open) return
  if (e.key === "Escape") {
    // Capture + stopImmediatePropagation keeps an underlying <dialog> (style B
    // sheet) from also handling Escape and closing both layers at once.
    e.preventDefault()
    e.stopPropagation()
    close()
  } else if (e.key === "Tab") {
    trapTab(e)
  } else if (e.key === "ArrowLeft") {
    e.preventDefault()
    prev()
  } else if (e.key === "ArrowRight") {
    e.preventDefault()
    next()
  }
}

watch(
  () => props.index,
  (value) => {
    current.value = value
    errorSrc.value = null
  },
)

watch(
  () => props.open,
  async (open) => {
    if (open) {
      previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null
      lockScroll()
      errorSrc.value = null
      loading.value = true
      await nextTick()
      closeBtn.value?.focus()
    } else {
      unlockScroll()
      loading.value = false
      if (wasOpen) previousFocus?.focus?.()
      previousFocus = null
    }
    wasOpen = open
  },
  { immediate: true },
)

onMounted(() => {
  document.addEventListener("keydown", onKeydown, true)
})

onBeforeUnmount(() => {
  document.removeEventListener("keydown", onKeydown, true)
  unlockScroll()
})
</script>

<template>
  <div
    v-if="open"
    ref="root"
    class="fixed inset-0 z-50 grid place-items-center bg-black/90 p-4 md:p-6"
    role="dialog"
    aria-modal="true"
    tabindex="-1"
    :aria-label="dialogLabel"
  >
    <!-- Background overlay -->
    <div
      class="fixed inset-0 bg-black/90"
      @click.self="close"
    />

    <!-- Content container -->
    <div
      class="relative w-full max-w-full h-full max-h-full flex items-center justify-center"
      @click.self.stop
    >
      <!-- Previous -->
      <button
        v-if="hasPrev"
        type="button"
        class="absolute start-0 top-1/2 -translate-y-1/2 h-14 w-14 rounded-full bg-black/60 text-surface-200 flex items-center justify-center hover:bg-black/80 transition-colors focus:outline-none focus:ring-2 focus:ring-accent"
        :aria-label="labels.previous"
        @click="prev"
      >
        <Icon name="chevronLeft" :size="24" />
      </button>

      <!-- Next -->
      <button
        v-if="hasNext"
        type="button"
        class="absolute end-0 top-1/2 -translate-y-1/2 h-14 w-14 rounded-full bg-black/60 text-surface-200 flex items-center justify-center hover:bg-black/80 transition-colors focus:outline-none focus:ring-2 focus:ring-accent"
        :aria-label="labels.next"
        @click="next"
      >
        <Icon name="chevronRight" :size="24" />
      </button>

      <!-- Media -->
      <div class="relative max-h-[85vh] max-w-[90vw] flex items-center justify-center">
        <div v-if="errorSrc" class="text-center text-surface-400">
          <Icon name="alert" :size="48" class="mb-3 mx-auto" />
          <p class="text-sm">{{ labels.unable }}</p>
        </div>
        <img
          v-else-if="currentItem && currentItem.type !== 'video'"
          :key="currentItem.src"
          :src="currentItem.src"
          :alt="currentItem.alt"
          class="max-h-[85vh] max-w-[90vw] object-contain rounded-lg shadow-2xl"
          :class="{ animate: loading }"
          @load="handleImgLoad"
          @error="handleImgError"
        />
        <video
          v-else-if="currentItem"
          :key="currentItem.src"
          :src="currentItem.src"
          :alt="currentItem.alt"
          class="max-h-[85vh] max-w-[90vw] object-contain rounded-lg shadow-2xl"
          controls
          preload="metadata"
          :class="{ animate: loading }"
          @loadeddata="handleImgLoad"
          @error="handleImgError"
        ></video>
        <div v-if="loading" class="absolute inset-0 flex items-center justify-center bg-black/80 rounded-lg">
          <span class="text-xs text-surface-400 animate-pulse">{{ labels.loading }}</span>
        </div>
      </div>

      <!-- Caption -->
      <div v-if="currentItem?.title" class="absolute bottom-4 w-full text-center text-surface-400 text-sm">
        {{ currentItem.title }}
      </div>

      <!-- Close -->
      <button
        ref="closeBtn"
        type="button"
        class="absolute end-4 top-4 h-12 w-12 rounded-full bg-black/60 text-surface-200 flex items-center justify-center hover:bg-black/80 transition-colors focus:outline-none focus:ring-2 focus:ring-accent"
        :aria-label="labels.close"
        @click="close"
      >
        <Icon name="close" :size="24" />
      </button>

      <!-- Counter -->
      <div class="absolute bottom-4 end-4 text-xs text-surface-500">
        {{ formatIndex(current + 1) }} / {{ formatIndex(props.items.length) }}
      </div>
    </div>
  </div>
</template>

<style scoped>
.animate {
  opacity: 0.5;
  transition: opacity 0.2s;
}
</style>
