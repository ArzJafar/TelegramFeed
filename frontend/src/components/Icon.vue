<script setup lang="ts">
// Consistent stroke icon set (24x24, heroicons outline style, currentColor).
import { computed } from "vue"

const props = defineProps<{
  name: string
  size?: number
}>()

const paths: Record<string, string> = {
  logo: 'M12 3l9 5-9 5-9-5 9-5zm0 8.5v5l-9-5 9-5zm0 0l9 5',
  feed: 'M4 6h16M4 12h16M4 18h10',
  mail: 'M4 6h16v12H4zM4 7l8 6 8-6',
  bookmark: 'M6 4h12v16l-6-4-6 4V4z',
  channels: 'M3 8l9-5 9 5-9 5-9-5zm0 8l9 5 9-5',
  folder: 'M3 6h7l2 2h10v12H3V6zm0 4h18',
  sync: 'M12 8V4L8 8l4 4V8c-3.3 0-6 2.7-6 6s2.7 6 6 6 6-2.7 6-6c0-2-1-3.8-2.5-5L12 8z',
  settings: 'M12 8a4 4 0 100 8 4 4 0 000-8zM19 12a7 7 0 01-.4 1.4l2 1.5-2 3.4-2-1a7 7 0 01-1.6 1.4L16 21l-1.5 2L13.5 18a7 7 0 01-1.8 1.4L12 21l-1.5-2-3.4 1.4 1-3.4A7 7 0 016 12a7 7 0 01-.4-1.4l-2-1.5 2-3.4 2 1A7 7 0 018 3l1.5-2L13.5 5a7 7 0 011.8-1.4L16 2l1.5 2L18 3a7 7 0 01.4 1.4L21 6l-2 3.4 2 1.5-2 3.4A7 7 0 0119 12z',
  search: 'M11 4a7 7 0 100 14 7 7 0 000-14zM16 16l5 5',
  menu: 'M4 6h16M4 12h16M4 18h16',
  close: 'M6 6l12 12M18 6L6 18',
  user: 'M12 12a4 4 0 100-8 4 4 0 000 8zm-8 8a8 8 0 0116 0',
  logout: 'M15 4h-4a2 2 0 00-2 2v12a2 2 0 002 2h4m4-12l-4-4m4 4l-4 4M4 12h8',
  arrow: 'M9 5l-7 7 7 7M2 12h19',
  plus: 'M12 5v14M5 12h14',
  chevronDown: 'M6 9l6 6 6-6',
  chevronLeft: 'M15 18l-6-6 6-6',
  chevronRight: 'M9 6l6 6-6 6',
  trash: 'M4 7h16M9 7V5h6v2M6 7l1 13h10l1-13',
  check: 'M4 12l5 5L20 6',
  x: 'M6 6l12 12M18 6L6 18',
  eye: 'M12 5a7 7 0 017 7 7 7 0 01-7 7 7 7 0 01-7-7 7 7 0 017-7zm0 9a2 2 0 100-4 2 2 0 000 4z',
  arrowRight: 'M9 5l-7 7 7 7M2 12h19',
  clock: 'M12 3a9 9 0 100 18 9 9 0 000-18zm0 5v4l3 2',
  alert: 'M12 9v4m0 4v.1M10.3 4L2.6 18a1 1 0 001 1.5h17.8a1 1 0 001-1.5L13.7 4a1 1 0 00-1.4 0z',
  external: 'M14 3h7v7M21 3l-8 8M17 14v4a1 1 0 01-1 1H5a1 1 0 01-1-1V8a1 1 0 011-1h4',
  image: 'M4 4h16v16H4V4zm4 8l3 3 3-3 3 3 3-3',
  link: 'M10 14a4 4 0 006 0l2-2a4 4 0 00-6-6l-1 1m6 6a4 4 0 00-6 0l-2 2a4 4 0 006 6l1-1',
  file: 'M7 3h7l5 5v13H7V3zm0 0v13h7l5-5v-8H7z',
  telegram: 'M12 2l3.5 9L24 12l-14 6 4-10L12 2zm0 0L5 18l7-3 2 2-2 3-2-5-1-1z',
  filter: 'M4 6h16l-6 7v5l-4 2v-7L4 6z',
  more: 'M5.5 12h.01M12 12h.01M18.5 12h.01',
  spark: 'M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3zm7 9l1 2.5L20.5 16l-2.5 1 1 2.5-2-1-2 1 1-2.5-2.5-1 1-2.5L19 14l1-2.5z',
}

const svg = computed(() => paths[props.name] ?? paths.feed)
const stroke = computed(() => props.size ?? 20)
</script>

<template>
  <svg
    xmlns="http://www.w3.org/2000/svg"
    viewBox="0 0 24 24"
    :width="stroke"
    :height="stroke"
    fill="none"
    stroke="currentColor"
    stroke-width="1.6"
    stroke-linecap="round"
    stroke-linejoin="round"
    role="img"
    aria-hidden="true"
  >
    <path :d="svg" />
  </svg>
</template>
