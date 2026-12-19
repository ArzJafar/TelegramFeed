<script setup lang="ts">
import { computed } from "vue"

const props = defineProps<{
  label?: string
  size?: "sm" | "md" | "lg"
  src?: string
}>() as {
  label?: string
  size?: "sm" | "md" | "lg"
  src?: string
}

const sizeMap: Record<string, string> = {
  sm: "h-6 w-6 text-[0.7rem]",
  md: "h-8 w-8 text-sm",
  lg: "h-10 w-10 text-base",
}

const initials = computed(() => {
  const label = props.label || ""
  const parts = label.trim().split(/\s+/)
  if (parts.length >= 2) {
    return (parts[0].charAt(0) + parts[parts.length - 1].charAt(0)).toUpperCase()
  }
  return label.charAt(0).toUpperCase()
})
</script>

<template>
  <div
    :class="[
      'flex shrink-0 items-center justify-center rounded-full border border-surface-700 bg-surface-800 text-surface-300 font-medium select-none',
      sizeMap[props.size ?? 'md'],
    ]"
    :aria-label="label"
  >
    <img v-if="src" :src="src" :alt="label" class="w-full h-full object-cover rounded-full" />
    <span v-else>{{ initials }}</span>
  </div>
</template>
