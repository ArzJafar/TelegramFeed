<script setup lang="ts">
import { ref } from "vue"

const props = defineProps<{
  title?: string
  open?: boolean
  closeOnOverlayClick?: boolean
}>() as {
  title?: string
  open?: boolean
  closeOnOverlayClick?: boolean
}

const emit = defineEmits<{
  (e: "update:open", value: boolean): void
  (e: "close"): void
}>()

const innerRef = ref<HTMLDivElement | null>(null)

function close() {
  emit("update:open", false)
  emit("close")
}

function handleOverlayClick(e: MouseEvent) {
  if (props.closeOnOverlayClick !== false && e.target === e.currentTarget) {
    close()
  }
}
</script>

<template>
  <teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 z-50 flex items-center justify-center"
      @click.self="handleOverlayClick"
    >
      <div class="fixed inset-0 bg-black/60 backdrop-blur-sm transition-opacity duration-tf" />
      <div
        class="fixed inset-0 z-10 flex items-center justify-center p-4"
        @click.self.stop
      >
        <div
          ref="innerRef"
          class="w-full max-w-lg rounded-card bg-surface-900 border border-surface-700 shadow-card transition-duration-base"
          role="dialog"
          aria-modal="true"
          aria-labelledby="dialog-title"
        >
          <div class="flex items-center justify-between px-4 py-3 border-b border-surface-800">
            <h3 id="dialog-title" class="text-sm font-semibold text-surface-100">{{ title }}</h3>
            <button
              @click="close"
              class="rounded-md p-1.5 text-surface-500 hover:bg-surface-800 hover:text-surface-100 transition-colors"
              aria-label="Close dialog"
            >
              <span class="text-sm">×</span>
            </button>
          </div>
          <div class="px-4 py-4">
            <slot name="header" />
          </div>
          <div class="px-4 py-3">
            <slot />
          </div>
          <div class="px-4 py-3 border-t border-surface-800 flex justify-end gap-2">
            <slot name="footer" />
          </div>
        </div>
      </div>
    </div>
  </teleport>
</template>
