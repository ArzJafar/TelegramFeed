<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, computed } from "vue"
import Icon from "@/components/Icon.vue"

const props = defineProps<{
  open: boolean
  items: { src: string; alt: string; title?: string; type?: string }[]
  index: number
}>() as {
  open: boolean
  items: { src: string; alt: string; title?: string; type?: string }[]
  index: number
}

const emit = defineEmits<{
  (e: "update:open", value: boolean): void
  (e: "close"): void
  (e: "error", src: string): void
}>()

const current = ref<number>(props.index)
const loading = ref(false)
const errorSrc = ref<string | null>(null)

const currentItem = computed(() => props.items[current.value])
const hasPrev = computed(() => current.value > 0)
const hasNext = computed(() => current.value < props.items.length - 1)

function close() {
  emit("update:open", false)
  emit("close")
}

function prev() {
  if (hasPrev.value) current.value -= 1
  errorSrc.value = null
}

function next() {
  if (hasNext.value) current.value += 1
  errorSrc.value = null
}

function handleImgError() {
  errorSrc.value = currentItem.value?.src ?? null
  emit("error", errorSrc.value ?? "")
}

function handleImgLoad() {
  loading.value = false
}

function onKeydown(e: KeyboardEvent) {
  if (!props.open) return
  if (e.key === "Escape") close()
  else if (e.key === "ArrowLeft") prev()
  else if (e.key === "ArrowRight") next()
}

onMounted(() => {
  document.addEventListener("keydown", onKeydown)
})

onBeforeUnmount(() => {
  document.removeEventListener("keydown", onKeydown)
})
</script>

<template>
  <div
    v-if="open"
    class="fixed inset-0 z-50 grid place-items-center bg-black/90 p-4 md:p-6"
    role="dialog"
    aria-modal="true"
    :aria-label="`Media preview, ${current + 1} of ${props.items.length}`"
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
        aria-label="Previous image"
        @click="prev"
      >
        <Icon name="chevronLeft" :size="24" />
      </button>

      <!-- Next -->
      <button
        v-if="hasNext"
        type="button"
        class="absolute end-0 top-1/2 -translate-y-1/2 h-14 w-14 rounded-full bg-black/60 text-surface-200 flex items-center justify-center hover:bg-black/80 transition-colors focus:outline-none focus:ring-2 focus:ring-accent"
        aria-label="Next image"
        @click="next"
      >
        <Icon name="chevronRight" :size="24" />
      </button>

      <!-- Media -->
      <div class="relative max-h-[85vh] max-w-[90vw] flex items-center justify-center">
        <div v-if="errorSrc" class="text-center text-surface-400">
          <Icon name="alert" :size="48" class="mb-3 mx-auto" />
          <p class="text-sm">Unable to load media</p>
        </div>
        <img
          v-else-if="currentItem && currentItem.type !== 'video'"
          :src="currentItem.src"
          :alt="currentItem.alt"
          class="max-h-[85vh] max-w-[90vw] object-contain rounded-lg shadow-2xl"
          :class="{ animate: loading }"
          @load="handleImgLoad"
          @error="handleImgError"
        />
        <video
          v-else-if="currentItem"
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
          <span class="text-xs text-surface-400 animate-pulse">Loading…</span>
        </div>
      </div>

      <!-- Caption -->
      <div v-if="currentItem?.title" class="absolute bottom-4 w-full text-center text-surface-400 text-sm">
        {{ currentItem.title }}
      </div>

      <!-- Close -->
      <button
        type="button"
        class="absolute end-4 top-4 h-12 w-12 rounded-full bg-black/60 text-surface-200 flex items-center justify-center hover:bg-black/80 transition-colors focus:outline-none focus:ring-2 focus:ring-accent"
        aria-label="Close preview"
        @click="close"
      >
        <Icon name="close" :size="24" />
      </button>

      <!-- Counter -->
      <div class="absolute bottom-4 end-4 text-xs text-surface-500">
        {{ current + 1 }} / {{ props.items.length }}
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
