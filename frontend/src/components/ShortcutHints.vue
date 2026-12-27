<script setup lang="ts">
import { useI18n } from "vue-i18n"

withDefaults(defineProps<{ compact?: boolean }>(), { compact: false })

const { t } = useI18n()
</script>

<template>
  <ul class="tf-keys" :class="{ 'is-compact': compact }">
    <li>
      <kbd dir="ltr">/</kbd>
      <span>{{ t("common.search") }}</span>
    </li>
    <li>
      <kbd dir="ltr">J</kbd>
      <kbd dir="ltr">K</kbd>
      <span>{{ t("shortcuts.move") }}</span>
    </li>
    <li>
      <kbd dir="ltr">E</kbd>
      <span>{{ t("shortcuts.read") }}</span>
    </li>
    <li>
      <kbd dir="ltr">B</kbd>
      <span>{{ t("shortcuts.bookmark") }}</span>
    </li>
    <li>
      <kbd dir="ltr">O</kbd>
      <span>{{ t("shortcuts.telegram") }}</span>
    </li>
  </ul>
</template>
