<script setup lang="ts">
import { useId } from "vue"
import {
  SelectContent,
  SelectIcon,
  SelectItem,
  SelectItemIndicator,
  SelectItemText,
  SelectPortal,
  SelectRoot,
  SelectTrigger,
  SelectValue,
  SelectViewport,
} from "reka-ui"

export interface SelectOption {
  value: string
  label: string
}

const props = withDefaults(
  defineProps<{
    modelValue: string
    options: SelectOption[]
    label: string
    hint?: string
    id?: string
    disabled?: boolean
    placeholder?: string
  }>(),
  { disabled: false },
)

const emit = defineEmits<{
  (e: "update:modelValue", value: string): void
}>()

const generatedId = useId()
const selectId = props.id ?? `tf-select-${generatedId}`
// Reka UI reserves "" to clear selection, so map an empty option/model to a sentinel.
const EMPTY_VALUE = "__tf_empty__"

function encode(value: string): string {
  return value === "" ? EMPTY_VALUE : value
}

function onUpdate(value: unknown) {
  if (value == null || value === EMPTY_VALUE) {
    emit("update:modelValue", "")
    return
  }
  emit("update:modelValue", String(value))
}
</script>

<template>
  <div class="tf-field">
    <label class="tf-field-label" :for="selectId">{{ label }}</label>
    <SelectRoot :model-value="encode(modelValue)" :disabled="disabled" @update:model-value="onUpdate">
      <SelectTrigger :id="selectId" class="tf-select-trigger" :aria-label="label">
        <SelectValue class="tf-select-value" :placeholder="placeholder" />
        <SelectIcon class="tf-select-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24"><path d="m6 9 6 6 6-6" /></svg>
        </SelectIcon>
      </SelectTrigger>
      <SelectPortal>
        <SelectContent class="tf-select-content" position="popper" :side-offset="6">
          <SelectViewport class="tf-select-viewport">
            <SelectItem
              v-for="option in options"
              :key="encode(option.value)"
              :value="encode(option.value)"
              class="tf-select-item"
            >
              <SelectItemText>{{ option.label }}</SelectItemText>
              <SelectItemIndicator class="tf-select-indicator" aria-hidden="true">✓</SelectItemIndicator>
            </SelectItem>
          </SelectViewport>
        </SelectContent>
      </SelectPortal>
    </SelectRoot>
    <span v-if="hint" class="tf-field-hint">{{ hint }}</span>
  </div>
</template>
