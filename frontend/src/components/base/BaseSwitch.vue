<script setup lang="ts">
import { useId } from "vue"
import { SwitchRoot, SwitchThumb } from "reka-ui"

const props = withDefaults(
  defineProps<{
    modelValue: boolean
    label: string
    id?: string
    disabled?: boolean
  }>(),
  { disabled: false },
)

const emit = defineEmits<{
  (e: "update:modelValue", value: boolean): void
}>()

const generatedId = useId()
const switchId = props.id ?? `tf-switch-${generatedId}`

function onUpdate(value: unknown) {
  emit("update:modelValue", Boolean(value))
}
</script>

<template>
  <div class="tf-switch-row">
    <label class="tf-switch-label" :for="switchId">{{ label }}</label>
    <SwitchRoot
      :id="switchId"
      :model-value="modelValue"
      :disabled="disabled"
      class="tf-switch-root"
      @update:model-value="onUpdate"
    >
      <SwitchThumb class="tf-switch-thumb" />
    </SwitchRoot>
  </div>
</template>

<style>
.tf-switch-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.tf-switch-label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-2);
}
.tf-switch-root {
  width: 48px;
  height: 32px;
  flex: none;
  padding: 4px;
  border: 0;
  border-radius: 999px;
  background: var(--line-strong);
  cursor: pointer;
  transition: background-color 140ms var(--ease);
}
.tf-switch-root[data-state="checked"] {
  background: var(--accent);
}
.tf-switch-root:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.tf-switch-thumb {
  display: block;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: var(--surface);
  box-shadow: var(--shadow-thin);
  transition: transform 140ms var(--ease);
  transform: translateX(0);
}
[dir="rtl"] .tf-switch-thumb[data-state="checked"] {
  transform: translateX(-16px);
}
[dir="ltr"] .tf-switch-thumb[data-state="checked"] {
  transform: translateX(16px);
}
.tf-switch-row {
  min-height: 36px;
}
@media (max-width: 640px) {
  .tf-switch-row {
    min-height: 44px;
  }
}
</style>
