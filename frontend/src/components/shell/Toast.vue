<script setup lang="ts">
import { useToast } from "@/composables/useToast"

const { message, visible } = useToast()
</script>

<template>
  <div class="sh-toast" :class="{ show: visible }" role="status" aria-live="polite" aria-atomic="true">
    {{ message }}
  </div>
</template>
