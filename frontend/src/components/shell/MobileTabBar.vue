<script setup lang="ts">
import { RouterLink } from "vue-router"

const items = [
  { to: { name: "feed" }, label: "خوراک" },
  { to: { name: "feed", query: { filter: "bm" } }, label: "نشان‌ها" },
  { to: { name: "channels" }, label: "کانال‌ها" },
  { to: { name: "settings" }, label: "تنظیمات" },
]
</script>

<template>
  <nav class="tabbar" aria-label="ناوبری موبایل">
    <RouterLink
      v-for="item in items"
      :key="item.label"
      :to="item.to"
      class="nav"
      active-class="on"
      :aria-label="item.label"
    >
      {{ item.label }}
    </RouterLink>
  </nav>
</template>