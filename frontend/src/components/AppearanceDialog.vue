<script setup lang="ts">
import { useI18n } from "vue-i18n"
import BaseDialog from "@/components/base/BaseDialog.vue"
import AppearanceControls from "@/components/AppearanceControls.vue"

defineProps<{ open: boolean }>()
const emit = defineEmits<{ (e: "update:open", value: boolean): void }>()
const { t } = useI18n()
</script>

<template>
  <BaseDialog
    :open="open"
    :title="t('common.appearance')"
    :description="t('common.appearanceHint')"
    size="md"
    @update:open="emit('update:open', $event)"
  >
    <AppearanceControls />
    <template #footer>
      <button type="button" class="tf-btn tf-btn--primary" @click="emit('update:open', false)">
        {{ t("common.close") }}
      </button>
    </template>
  </BaseDialog>
</template>
