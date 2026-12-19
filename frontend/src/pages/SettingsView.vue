<script setup lang="ts">
import { computed, onMounted, ref } from "vue"
import { api, type Setting } from "@/api/client"
import Card from "@/components/ui/Card.vue"
import Button from "@/components/ui/Button.vue"
import Input from "@/components/ui/Input.vue"

const settings = ref<Setting[]>([])
const loading = ref(false)
const error = ref<string | null>(null)
const draft = ref<Record<string, string>>({})
const saving = ref(false)

const dirty = computed(() =>
  settings.value.some((s) => (draft.value[s.key] ?? "") !== (s.value ?? "")),
)

async function load() {
  loading.value = true
  error.value = null
  try {
    settings.value = await api.settings()
    draft.value = Object.fromEntries(settings.value.map((s) => [s.key, s.value ?? ""]))
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Failed"
  } finally {
    loading.value = false
  }
}

async function save() {
  error.value = null
  saving.value = true
  try {
    for (const s of settings.value) {
      await api.updateSetting(s.key, draft.value[s.key] ?? null)
    }
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Failed"
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="mx-auto w-full max-w-3xl p-4 sm:p-6">
    <header class="mb-6 flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-2xl font-semibold text-surface-100">Settings</h1>
        <p class="mt-1 text-sm text-surface-400">Manage application configuration.</p>
      </div>
      <Button @click="save" :loading="saving" :disabled="!dirty || saving">Save changes</Button>
    </header>

    <div v-if="error" role="alert" class="mb-4 rounded-card border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300">
      {{ error }}
    </div>

    <div v-if="loading" class="space-y-3">
      <Card v-for="n in 4" :key="n" bordered>
        <div class="h-3 w-1/4 animate-pulse rounded bg-surface-800"></div>
        <div class="mt-3 h-8 w-full animate-pulse rounded bg-surface-800/60"></div>
      </Card>
    </div>

    <div v-else-if="!settings.length" class="rounded-card border border-dashed border-surface-700 p-12 text-center text-sm text-surface-400">
      No settings available.
    </div>

    <div v-else class="space-y-3">
      <Card v-for="s in settings" :key="s.key" bordered>
        <div class="text-sm font-medium text-surface-100">{{ s.key }}</div>
        <div class="mt-3">
          <Input
            v-model="draft[s.key]"
            type="text"
            :label="s.description ? undefined : s.key"
            :helper="s.description ?? undefined"
          />
        </div>
      </Card>
    </div>
  </div>
</template>
