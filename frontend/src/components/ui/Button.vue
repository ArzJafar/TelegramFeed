<script setup lang="ts">
import { computed } from "vue"

interface ButtonEmits {
  (e: "click"): void
}

const props = defineProps<{
  variant?: "solid" | "outline" | "ghost" | "danger"
  size?: "sm" | "md" | "lg"
  disabled?: boolean
  loading?: boolean
  type?: "button" | "submit" | "reset"
  icon?: "none" | "left" | "right"
}>() as {
  variant?: "solid" | "outline" | "ghost" | "danger"
  size?: "sm" | "md" | "lg"
  disabled?: boolean
  loading?: boolean
  type?: "button" | "submit" | "reset"
  icon?: "none" | "left" | "right"
}

const emit = defineEmits<ButtonEmits>()

const classes = computed(() => {
  const base =
    "inline-flex items-center justify-center gap-2 rounded-button font-medium transition-colors duration-tf focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50"
  const variants: Record<string, string> = {
    solid:
      "bg-accent text-white hover:bg-accent-dark shadow-sm",
    outline:
      "border border-surface-700 bg-surface-900 text-surface-200 hover:bg-surface-800 hover:border-surface-600",
    ghost:
      "bg-transparent text-surface-300 hover:bg-surface-800 hover:text-surface-100",
    danger:
      "bg-red-500/90 text-white hover:bg-red-500 hover:shadow-sm",
  }
  const sizes: Record<string, string> = {
    sm: "px-2.5 py-1.5 text-xs",
    md: "px-4 py-2 text-sm",
    lg: "px-5 py-2.5 text-base",
  }
  return [base, variants[props.variant ?? "solid"], sizes[props.size ?? "md"]].join(" ")
})
</script>

<template>
  <button
    :type="type ?? 'button'"
    :disabled="disabled || loading"
    :class="classes"
    @click="emit('click')"
    :aria-busy="loading"
  >
    <span v-if="loading" class="flex h-4 w-4 shrink-0 rounded-full border-2 border-current border-t-transparent animate-spin" aria-hidden="true"></span>
    <slot v-if="!loading" name="left" />
    <slot />
    <slot v-if="!loading" name="right" />
  </button>
</template>
