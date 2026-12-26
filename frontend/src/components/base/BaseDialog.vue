<script setup lang="ts">
import { useI18n } from "vue-i18n"
import {
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogOverlay,
  DialogPortal,
  DialogRoot,
  DialogTitle,
} from "reka-ui"
import Icon from "@/components/Icon.vue"

withDefaults(
  defineProps<{
    open: boolean
    title: string
    description?: string
    size?: "sm" | "md" | "lg"
  }>(),
  { size: "md" },
)

const emit = defineEmits<{
  (e: "update:open", value: boolean): void
}>()

const { t } = useI18n()

function onOpenChange(value: boolean) {
  emit("update:open", Boolean(value))
}
</script>

<template>
  <DialogRoot :open="open" @update:open="onOpenChange">
    <DialogPortal>
      <DialogOverlay class="tf-dialog-overlay" />
      <DialogContent
        class="tf-dialog-content"
        :class="`tf-dialog-content--${size}`"
      >
        <header class="tf-dialog-head">
          <DialogTitle class="tf-dialog-title">{{ title }}</DialogTitle>
          <DialogClose class="tf-icon-btn" :aria-label="t('common.close')">
            <Icon name="close" :size="18" />
          </DialogClose>
        </header>
        <DialogDescription v-if="description" class="tf-dialog-desc">
          {{ description }}
        </DialogDescription>
        <DialogDescription v-else class="sr-only">{{ title }}</DialogDescription>
        <div class="tf-dialog-body">
          <slot />
        </div>
        <footer v-if="$slots.footer" class="tf-dialog-foot">
          <slot name="footer" />
        </footer>
      </DialogContent>
    </DialogPortal>
  </DialogRoot>
</template>
