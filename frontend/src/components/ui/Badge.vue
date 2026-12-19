<script setup lang="ts">
import { computed } from "vue"
const props = defineProps<{
  variant?: "default" | "success" | "warning" | "error" | "info"
  size?: "sm" | "md"
}>() as {
  variant?: "default" | "success" | "warning" | "error" | "info"
  size?: "sm" | "md"
}

const classes = computed(() => {
  const base = "inline-flex items-center gap-2 rounded-full px-2.5 py-0.5 whitespace-nowrap"
  const variants: Record<string, string> = {
    default: "border border-surface-700 bg-surface-900 text-surface-300 text-xs",
    success: "border border-green-500/30 bg-green-500/10 text-green-400 text-xs",
    warning: "border border-yellow-500/30 bg-yellow-500/10 text-yellow-400 text-xs",
    error: "border border-red-500/30 bg-red-500/10 text-red-400 text-xs",
    info: "border border-surface-700 bg-surface-800 text-surface-400 text-xs",
  }
  const sizes: Record<string, string> = {
    sm: "px-2 py-0.5 text-[0.75rem]",
    md: "px-2.5 py-0.5 text-xs",
  }
  return [base, variants[props.variant ?? "default"], sizes[props.size ?? "md"]].join(" ")
})
</script>

<template>
  <span :class="classes"><slot /></span>
</template>
