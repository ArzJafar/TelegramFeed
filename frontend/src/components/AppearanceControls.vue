<script setup lang="ts">
import { computed } from "vue"
import { useI18n } from "vue-i18n"
import BaseSelect from "@/components/base/BaseSelect.vue"
import {
  useUiStore,
  type AppStyle,
  type ReaderFont,
  type ReaderSize,
  type ThemeMode,
} from "@/stores/ui"
import type { AppLocale } from "@/i18n"

const { t } = useI18n()
const ui = useUiStore()

const styleOptions = computed(() => [
  { value: "a", label: t("style.a") },
  { value: "b", label: t("style.b") },
])
const themeOptions = computed(() => [
  { value: "light", label: t("common.light") },
  { value: "dark", label: t("common.dark") },
  { value: "system", label: t("common.system") },
])
const localeOptions = computed(() => [
  { value: "fa", label: t("common.persian") },
  { value: "en", label: t("common.english") },
])
const fontOptions = computed(() => [
  { value: "naskh", label: t("common.fontNaskh") },
  { value: "estedad", label: t("common.fontEstedad") },
  { value: "vazirmatn", label: t("common.fontVazirmatn") },
])
const sizeOptions = computed(() => [
  { value: "sm", label: t("common.sizeSmall") },
  { value: "md", label: t("common.sizeMedium") },
  { value: "lg", label: t("common.sizeLarge") },
  { value: "xl", label: t("common.sizeXLarge") },
])
</script>

<template>
  <div class="tf-appearance">
    <BaseSelect
      :model-value="ui.style"
      :options="styleOptions"
      :label="t('common.style')"
      :hint="ui.style === 'b' ? t('style.bHint') : t('style.aHint')"
      @update:model-value="ui.setStyle($event as AppStyle)"
    />
    <BaseSelect
      :model-value="ui.themeMode"
      :options="themeOptions"
      :label="t('common.theme')"
      @update:model-value="ui.setThemeMode($event as ThemeMode)"
    />
    <BaseSelect
      :model-value="ui.locale"
      :options="localeOptions"
      :label="t('common.language')"
      @update:model-value="ui.setLocale($event as AppLocale)"
    />
    <BaseSelect
      :model-value="ui.readerFont"
      :options="fontOptions"
      :label="t('common.readerFont')"
      @update:model-value="ui.setReaderFont($event as ReaderFont)"
    />
    <BaseSelect
      :model-value="ui.readerSize"
      :options="sizeOptions"
      :label="t('common.readerSize')"
      @update:model-value="ui.setReaderSize($event as ReaderSize)"
    />
    <div class="tf-appearance-preview" aria-hidden="true">
      <span class="tf-appearance-preview-label">{{ t("common.preview") }}</span>
      <p class="tf-read tf-prose">{{ t("common.previewSample") }}</p>
    </div>
  </div>
</template>
