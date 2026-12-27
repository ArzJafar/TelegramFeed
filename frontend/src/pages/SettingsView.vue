<script setup lang="ts">
import { computed, onMounted, ref } from "vue"
import { useRouter } from "vue-router"
import { useI18n } from "vue-i18n"
import { api, type Setting } from "@/api/client"
import AppearanceControls from "@/components/AppearanceControls.vue"
import Icon from "@/components/Icon.vue"
import { useToast } from "@/composables/useToast"
import { useAuthStore } from "@/stores/auth"

const { t } = useI18n()
const auth = useAuthStore()
const router = useRouter()
const { show } = useToast()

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
  } catch {
    error.value = t("settings.failedLoad")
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
    show(t("common.saved"))
  } catch {
    error.value = t("settings.failedSave")
  } finally {
    saving.value = false
  }
}

async function logout() {
  await auth.logout()
  await router.push({ name: "login" })
}

onMounted(load)
</script>

<template>
  <div class="pg-page pg-page--narrow">
    <header class="pg-head">
      <div>
        <p class="pg-eyebrow">{{ t("nav.settings") }}</p>
        <h1>{{ t("settings.title") }}</h1>
        <p class="pg-sub">{{ t("settings.subtitle") }}</p>
      </div>
    </header>

    <p v-if="error" class="pg-alert" role="alert">{{ error }}</p>

    <section class="pg-card" aria-labelledby="settings-appearance-title">
      <h2 id="settings-appearance-title" class="pg-card-title">{{ t("settings.appearanceTitle") }}</h2>
      <p class="pg-card-sub">{{ t("settings.appearanceHelp") }}</p>
      <AppearanceControls />
    </section>

    <section class="pg-card" aria-labelledby="settings-server-title">
      <div class="pg-card-head">
        <div>
          <h2 id="settings-server-title" class="pg-card-title">{{ t("settings.serverTitle") }}</h2>
          <p class="pg-card-sub">{{ t("settings.serverHelp") }}</p>
        </div>
        <button
          type="button"
          class="pg-btn pg-btn-primary"
          :disabled="!dirty || saving"
          @click="save"
        >
          {{ saving ? t("settings.saving") : t("settings.saveChanges") }}
        </button>
      </div>

      <div v-if="loading" class="pg-settings-list" aria-busy="true">
        <div v-for="n in 4" :key="n" class="pg-settings-row">
          <div class="pg-skeleton-line w-40" />
          <div class="pg-skeleton-line w-70" />
        </div>
      </div>
      <div v-else-if="!settings.length" class="pg-empty pg-empty--compact">
        <span class="pg-empty-mark" aria-hidden="true"><Icon name="settings" :size="22" /></span>
        <p>{{ t("settings.noSettings") }}</p>
      </div>
      <div v-else class="pg-settings-list">
        <div v-for="s in settings" :key="s.key" class="pg-field">
          <label class="pg-label pg-label--code" :for="`setting-${s.key}`" dir="ltr">{{ s.key }}</label>
          <input
            :id="`setting-${s.key}`"
            v-model="draft[s.key]"
            class="pg-input"
            type="text"
            :aria-describedby="s.description ? `setting-${s.key}-hint` : undefined"
          />
          <p v-if="s.description" :id="`setting-${s.key}-hint`" class="pg-hint">{{ s.description }}</p>
        </div>
      </div>
    </section>

    <section class="pg-card" aria-labelledby="settings-account-title">
      <h2 id="settings-account-title" class="pg-card-title">{{ t("settings.accountTitle") }}</h2>
      <p class="pg-card-sub">
        {{ t("settings.signedInAs", { username: auth.user?.username ?? "" }) }}
      </p>
      <div class="pg-account-actions">
        <button type="button" class="pg-btn pg-btn-danger" @click="logout">
          <Icon name="logout" :size="16" />
          {{ t("settings.logout") }}
        </button>
      </div>
    </section>
  </div>
</template>
