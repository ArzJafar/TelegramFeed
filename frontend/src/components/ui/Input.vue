<script setup lang="ts">
import { computed } from "vue"

const props = defineProps<{
  modelValue?: string | number
  label?: string
  placeholder?: string
  type?: "text" | "email" | "password" | "number" | "search" | "url"
  disabled?: boolean
  error?: string | null
  helper?: string | null
}>() as {
  modelValue?: string | number
  label?: string
  placeholder?: string
  type?: "text" | "email" | "password" | "number" | "search" | "url"
  disabled?: boolean
  error?: string | null
  helper?: string | null
}

const emit = defineEmits<{
  (e: "update:modelValue", value: string): void
  (e: "blur"): void
}>()

const inputClasses = computed(() => [
  "flex w-full items-center rounded-input border px-3 py-2 text-sm bg-surface-900 text-surface-100 transition-colors duration-tf",
  props.error
    ? "border-red-500/50 focus-visible:ring-red-500 focus-visible:border-red-500"
    : "border-surface-700 focus-visible:border-accent focus-visible:ring-accent",
  props.disabled ? "opacity-50 cursor-not-allowed" : "",
].join(" "))
</script>

<template>
  <div class="space-y-1">
    <label v-if="label" class="text-xs font-medium text-surface-300">{{ label }}</label>
    <input
      :id="label"
      :type="type ?? 'text'"
      :model-value="modelValue"
      :placeholder="placeholder"
      :disabled="disabled"
      :class="inputClasses"
      @input="$emit('update:modelValue', ($event.target as HTMLInputElement).value)"
      @blur="emit('blur')"
      :aria-invalid="!!error"
      :aria-describedby="error ? `${label}-error` : undefined"
    />
    <p v-if="error" :id="`${label}-error`" class="text-xs text-red-300" role="alert">{{ error }}</p>
    <p v-else-if="helper" class="text-xs text-surface-500">{{ helper }}</p>
  </div>
</template>
