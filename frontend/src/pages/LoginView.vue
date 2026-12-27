<script setup lang="ts">
import { ref } from "vue"
import { useRouter } from "vue-router"
import { useI18n } from "vue-i18n"
import AppearanceDialog from "@/components/AppearanceDialog.vue"
import Icon from "@/components/Icon.vue"
import { useAuthStore } from "@/stores/auth"
import { useUiStore } from "@/stores/ui"

const { t } = useI18n()
const ui = useUiStore()
const auth = useAuthStore()
const router = useRouter()
const username = ref("")
const password = ref("")
const error = ref<string | null>(null)
const loading = ref(false)
const appearanceOpen = ref(false)

async function submit() {
  error.value = null
  loading.value = true
  try {
    await auth.login(username.value, password.value)
    await router.push({ name: "feed" })
  } catch (e) {
    error.value = e instanceof Error && e.message ? e.message : t("auth.loginFailed")
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="pg-auth">
    <a class="sh-skip" href="#auth-form">{{ t("auth.skipToForm") }}</a>
    <header class="pg-auth-top">
      <div class="pg-auth-brand">
        <span class="pg-brand-mark" aria-hidden="true">{{ ui.locale === "fa" ? "ت" : "T" }}</span>
        <div>
          <span class="pg-brand-name">{{ t("common.appName") }}</span>
          <span class="pg-brand-sub">{{ t("common.tagline") }}</span>
        </div>
      </div>
      <button type="button" class="pg-btn pg-btn-line pg-btn-sm" @click="appearanceOpen = true">
        <Icon name="settings" :size="15" />
        {{ t("common.appearance") }}
      </button>
    </header>

    <main class="pg-auth-card">
      <div class="pg-auth-mark" aria-hidden="true">{{ ui.locale === "fa" ? "ت" : "T" }}</div>
      <h1>{{ t("auth.loginTitle") }}</h1>
      <p class="pg-auth-sub">{{ t("auth.loginSubtitle") }}</p>

      <form id="auth-form" class="pg-form" @submit.prevent="submit">
        <div class="pg-field">
          <label class="pg-label" for="login-username">{{ t("auth.username") }}</label>
          <input
            id="login-username"
            v-model="username"
            class="pg-input"
            type="text"
            autocomplete="username"
            dir="auto"
            required
          />
        </div>
        <div class="pg-field">
          <label class="pg-label" for="login-password">{{ t("auth.password") }}</label>
          <input
            id="login-password"
            v-model="password"
            class="pg-input"
            type="password"
            autocomplete="current-password"
            required
          />
        </div>

        <p v-if="error" class="pg-alert" role="alert">{{ error }}</p>

        <button type="submit" class="pg-btn pg-btn-primary pg-btn-block" :disabled="loading">
          {{ loading ? t("auth.signingIn") : t("auth.signIn") }}
        </button>
      </form>
    </main>

    <footer class="pg-auth-foot">
      {{ t("common.appName") }} · {{ t("auth.brandTagline") }}
    </footer>

    <AppearanceDialog v-model:open="appearanceOpen" />
  </div>
</template>
