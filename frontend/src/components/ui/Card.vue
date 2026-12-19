<script setup lang="ts">
const props = defineProps<{
  padding?: "none" | "sm" | "md" | "lg"
  bordered?: boolean
  elevated?: boolean
}>() as {
  padding?: "none" | "sm" | "md" | "lg"
  bordered?: boolean
  elevated?: boolean
}

const padMap: Record<string, string> = {
  none: "p-0",
  sm: "p-3",
  md: "p-4",
  lg: "p-6",
}
</script>

<template>
  <div
    :class="[
      'rounded-card bg-surface-900',
      padMap[props.padding ?? 'md'],
      props.bordered ? 'border border-surface-800' : '',
      props.elevated ? 'shadow-card' : '',
    ]"
  >
    <slot />
  </div>
</template>
