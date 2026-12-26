<script setup lang="ts">
import { computed, onMounted, ref } from "vue"
import { useRouter } from "vue-router"
import { useI18n } from "vue-i18n"
import { api, ApiError } from "@/api/client"
import Icon from "@/components/Icon.vue"
import { useUiStore } from "@/stores/ui"
import { formatNumber } from "@/utils/format"
import { useToast } from "@/composables/useToast"

const { t } = useI18n()
const ui = useUiStore()
const router = useRouter()
const { show } = useToast()

const error = ref<string | null>(null)
const loading = ref(false)
const step = ref<"credentials" | "phone" | "code" | "password" | "done">("credentials")

const apiId = ref("")
const apiHash = ref("")
const phone = ref("")
const code = ref("")
const password = ref("")

const configured = ref(false)
const authorized = ref(false)
const needsPhone = ref(false)
const needsCode = ref(false)
const needsPassword = ref(false)

const steps = ["credentials", "phone", "code", "password"] as const
const stepIndex = computed(() => Math.max(0, steps.indexOf(step.value as (typeof steps)[number])))
const progress = computed(() => (step.value === "done" ? steps.length : stepIndex.value + 1))
const progressLabel = computed(() =>
  t("telegramSetup.progressLabel", {
    current: formatNumber(progress.value, ui.locale),
    total: formatNumber(steps.length, ui.locale),
  }),
)

async function loadStatus() {
  error.value = null
  loading.value = true
  try {
    const st = await api.telegramStatus()
    configured.value = st.configured
    authorized.value = st.authorized
    needsPhone.value = st.needs_phone
    needsCode.value = st.needs_code
    needsPassword.value = st.needs_password
    if (authorized.value) step.value = "done"
    else if (needsPhone.value) step.value = "credentials"
    else if (needsCode.value) step.value = "phone"
    else if (needsPassword.value) step.value = "password"
    else step.value = "credentials"
  } catch {
    error.value = t("telegramSetup.errorStatus")
  } finally {
    loading.value = false
  }
}

async function saveCredentials() {
  error.value = null
  loading.value = true
  try {
    const id = parseInt(apiId.value, 10)
    if (!id || apiHash.value.length < 10) {
      error.value = t("telegramSetup.errorInvalidCredentials")
      return
    }
    await api.telegramSetup({ api_id: id, api_hash: apiHash.value })
    await loadStatus()
  } catch {
    error.value = t("telegramSetup.errorSave")
  } finally {
    loading.value = false
  }
}

async function sendCode() {
  error.value = null
  loading.value = true
  try {
    if (!phone.value.startsWith("+") || phone.value.length < 7) {
      error.value = t("telegramSetup.errorInvalidPhone")
      return
    }
    await api.telegramConnectStart({ phone: phone.value })
    step.value = "code"
  } catch {
    error.value = t("telegramSetup.errorSend")
  } finally {
    loading.value = false
  }
}

async function verifyCode() {
  error.value = null
  loading.value = true
  try {
    await api.telegramConnectCode({ code: code.value })
    if (needsPassword.value) step.value = "password"
    else {
      step.value = "done"
      authorized.value = true
    }
  } catch (e) {
    if (e instanceof ApiError && e.status === 400 && e.message === "Two-step verification password required.") {
      step.value = "password"
    } else {
      error.value = t("telegramSetup.errorCode")
    }
  } finally {
    loading.value = false
  }
}

async function verifyPassword() {
  error.value = null
  loading.value = true
  try {
    await api.telegramConnectPassword({ password: password.value })
    step.value = "done"
    authorized.value = true
  } catch {
    error.value = t("telegramSetup.errorPassword")
  } finally {
    loading.value = false
  }
}

function finish() {
  show(t("common.saved"))
  router.push({ name: "channels" })
}

const showApiFields = computed(() => step.value === "credentials" && !configured.value)

onMounted(loadStatus)
</script>

<template>
  <div class="pg-page pg-page--narrow">
    <header class="pg-head pg-head--center">
      <div>
        <p class="pg-eyebrow">{{ t("nav.telegramSetup") }}</p>
        <h1>
          {{ t("telegramSetup.title") }}
          <span class="pg-title-note">{{ t("telegramSetup.optional") }}</span>
        </h1>
        <p class="pg-sub">{{ t("telegramSetup.subtitle") }}</p>
      </div>
    </header>

    <section class="pg-card pg-setup-card" aria-labelledby="tg-setup-step">
      <div class="pg-setup-progress">
        <div class="pg-setup-steps" role="progressbar" :aria-valuenow="progress" :aria-valuemin="1" :aria-valuemax="steps.length" :aria-label="progressLabel">
          <span
            v-for="(s, i) in steps"
            :key="s"
            class="pg-setup-dot"
            :class="{ 'is-done': i < progress, 'is-current': s === step }"
          />
        </div>
        <span class="pg-setup-progress-label">{{ progressLabel }}</span>
      </div>

      <p v-if="error" class="pg-alert" role="alert">{{ error }}</p>

      <div v-if="loading && step === 'credentials' && !configured" class="pg-settings-list" aria-busy="true">
        <div class="pg-skeleton-line w-40" />
        <div class="pg-skeleton-line w-70" />
      </div>

      <!-- Step 1: API credentials -->
      <div v-else-if="step === 'credentials'" class="pg-setup-step">
        <h2 id="tg-setup-step" class="pg-card-title">{{ t("telegramSetup.stepCredentials") }}</h2>
        <p class="pg-card-sub">
          {{ t("telegramSetup.getCredentials") }}
          <a href="https://my.telegram.org/apps" target="_blank" rel="noopener noreferrer" class="pg-link">
            {{ t("telegramSetup.myTelegramApps") }}
          </a>{{ t("telegramSetup.getCredentialsSuffix") }}
        </p>

        <div v-if="showApiFields" class="pg-form">
          <div class="pg-field">
            <label class="pg-label" for="tg-api-id">{{ t("telegramSetup.apiId") }}</label>
            <input
              id="tg-api-id"
              v-model="apiId"
              class="pg-input"
              type="number"
              inputmode="numeric"
              dir="ltr"
              placeholder="123456"
            />
          </div>
          <div class="pg-field">
            <label class="pg-label" for="tg-api-hash">{{ t("telegramSetup.apiHash") }}</label>
            <input
              id="tg-api-hash"
              v-model="apiHash"
              class="pg-input"
              type="text"
              dir="ltr"
              autocomplete="off"
              placeholder="abcdef1234567890..."
            />
          </div>
        </div>

        <p v-if="configured && !showApiFields" class="pg-setup-ok">
          <Icon name="check" :size="16" />
          {{ t("telegramSetup.credentialsConfigured") }}
        </p>

        <div class="pg-setup-actions">
          <button
            v-if="showApiFields"
            type="button"
            class="pg-btn pg-btn-primary pg-btn-block"
            :disabled="loading || !apiId || !apiHash"
            @click="saveCredentials"
          >
            {{ loading ? t("telegramSetup.saving") : t("telegramSetup.saveCredentials") }}
          </button>
          <button
            v-else
            type="button"
            class="pg-btn pg-btn-primary pg-btn-block"
            :disabled="loading"
            @click="step = 'phone'"
          >
            {{ t("telegramSetup.continue") }}
          </button>
        </div>
      </div>

      <!-- Step 2: Phone number -->
      <div v-else-if="step === 'phone'" class="pg-setup-step">
        <h2 id="tg-setup-step" class="pg-card-title">{{ t("telegramSetup.stepPhone") }}</h2>
        <p class="pg-card-sub">{{ t("telegramSetup.phoneHelp") }}</p>
        <div class="pg-form">
          <div class="pg-field">
            <label class="pg-label" for="tg-phone">{{ t("telegramSetup.phoneLabel") }}</label>
            <input
              id="tg-phone"
              v-model="phone"
              class="pg-input"
              type="tel"
              inputmode="tel"
              dir="ltr"
              autocomplete="tel"
              :placeholder="t('telegramSetup.phonePlaceholder')"
            />
          </div>
        </div>
        <div class="pg-setup-actions pg-setup-actions--split">
          <button type="button" class="pg-btn pg-btn-line" @click="step = 'credentials'">
            {{ t("telegramSetup.back") }}
          </button>
          <button
            type="button"
            class="pg-btn pg-btn-primary"
            :disabled="loading || !phone"
            @click="sendCode"
          >
            {{ loading ? t("telegramSetup.sending") : t("telegramSetup.sendCode") }}
          </button>
        </div>
      </div>

      <!-- Step 3: Verification code -->
      <div v-else-if="step === 'code'" class="pg-setup-step">
        <h2 id="tg-setup-step" class="pg-card-title">{{ t("telegramSetup.stepCode") }}</h2>
        <p class="pg-card-sub">{{ t("telegramSetup.codeHelp", { phone }) }}</p>
        <div class="pg-form">
          <div class="pg-field">
            <label class="pg-label" for="tg-code">{{ t("telegramSetup.codeLabel") }}</label>
            <input
              id="tg-code"
              v-model="code"
              class="pg-input"
              type="text"
              inputmode="numeric"
              dir="ltr"
              autocomplete="one-time-code"
              placeholder="12345"
            />
          </div>
        </div>
        <div class="pg-setup-actions pg-setup-actions--split">
          <button type="button" class="pg-btn pg-btn-line" @click="step = 'phone'">
            {{ t("telegramSetup.back") }}
          </button>
          <button
            type="button"
            class="pg-btn pg-btn-primary"
            :disabled="loading || !code"
            @click="verifyCode"
          >
            {{ loading ? t("telegramSetup.verifying") : t("telegramSetup.verifyCode") }}
          </button>
        </div>
      </div>

      <!-- Step 4: 2FA password -->
      <div v-else-if="step === 'password'" class="pg-setup-step">
        <h2 id="tg-setup-step" class="pg-card-title">{{ t("telegramSetup.stepPassword") }}</h2>
        <p class="pg-card-sub">{{ t("telegramSetup.passwordHelp") }}</p>
        <div class="pg-form">
          <div class="pg-field">
            <label class="pg-label" for="tg-password">{{ t("telegramSetup.passwordLabel") }}</label>
            <input
              id="tg-password"
              v-model="password"
              class="pg-input"
              type="password"
              autocomplete="current-password"
              placeholder="••••••••"
            />
          </div>
        </div>
        <div class="pg-setup-actions pg-setup-actions--split">
          <button type="button" class="pg-btn pg-btn-line" @click="step = 'phone'">
            {{ t("telegramSetup.back") }}
          </button>
          <button
            type="button"
            class="pg-btn pg-btn-primary"
            :disabled="loading || !password"
            @click="verifyPassword"
          >
            {{ loading ? t("telegramSetup.verifying") : t("telegramSetup.verifyPassword") }}
          </button>
        </div>
      </div>

      <!-- Done -->
      <div v-else class="pg-setup-done">
        <span class="pg-setup-check" aria-hidden="true"><Icon name="check" :size="26" /></span>
        <h2 id="tg-setup-step" class="pg-card-title">{{ t("telegramSetup.doneTitle") }}</h2>
        <p class="pg-card-sub">{{ t("telegramSetup.doneBody") }}</p>
        <button type="button" class="pg-btn pg-btn-primary pg-btn-block" @click="finish">
          {{ t("telegramSetup.finish") }}
        </button>
      </div>
    </section>

    <p class="pg-footnote">{{ t("telegramSetup.footnote") }}</p>
  </div>
</template>
