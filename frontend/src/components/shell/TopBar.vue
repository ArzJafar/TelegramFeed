<script setup lang="ts">
import { useUiStore } from "@/stores/ui"

const ui = useUiStore()
</script>

<template>
  <div class="top">
    <button class="search" type="button" aria-label="جستجو در همهٔ پیام‌ها" @click="ui.openPalette">
      <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">
        <circle cx="11" cy="11" r="7" />
        <path d="m20 20-3.5-3.5" />
      </svg>
      <span>جستجو در همهٔ پیام‌ها</span>
      <kbd>Ctrl K</kbd>
    </button>
    <button
      class="ib"
      type="button"
      :aria-label="ui.dir === 'rtl' ? 'تغییر جهت صفحه به انگلیسی' : 'تغییر جهت صفحه به فارسی'"
      @click="ui.toggleDir"
    >
      {{ ui.dir === "rtl" ? "EN" : "فا" }}
    </button>
    <button class="ib" type="button" aria-label="تغییر تم" @click="ui.toggleTheme">◐</button>
  </div>
</template>