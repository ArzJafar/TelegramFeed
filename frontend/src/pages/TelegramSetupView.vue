<script setup lang="ts">
import { computed, ref } from "vue"
import { useRouter } from "vue-router"
import { api, ApiError } from "@/api/client"
import Card from "@/components/ui/Card.vue"
import Button from "@/components/ui/Button.vue"
import Input from "@/components/ui/Input.vue"
import Badge from "@/components/ui/Badge.vue"
import Icon from "@/components/Icon.vue"

const router = useRouter()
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
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Failed to load status"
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
      error.value = "Enter a valid API ID and API Hash from https://my.telegram.org/apps"
      return
    }
    await api.telegramSetup({ api_id: id, api_hash: apiHash.value })
    await loadStatus()
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Failed to save credentials"
  } finally {
    loading.value = false
  }
}

async function sendCode() {
  error.value = null
  loading.value = true
  try {
    if (!phone.value.startsWith("+") || phone.value.length < 7) {
      error.value = "Enter phone with country code, e.g. +989123456789"
      return
    }
    await api.telegramConnectStart({ phone: phone.value })
    step.value = "code"
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Failed to send code"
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
      error.value = e instanceof Error ? e.message : "Invalid code"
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
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Invalid password"
  } finally {
    loading.value = false
  }
}

function finish() {
  router.push({ name: "channels" })
}

const showApiFields = computed(() => step.value === "credentials" && !configured.value)
</script>

<template>
  <div class="py-8">
    <div class="mx-auto w-full max-w-md">
      <div class="mb-8 text-center">
        <div class="mx-auto mb-4 grid h-12 w-12 place-items-center rounded-xl bg-gradient-to-br from-accent to-accent-dark text-white shadow-lg shadow-accent/30">
          <Icon name="telegram" :size="26" />
        </div>
        <h1 class="text-xl font-semibold text-surface-100">Telegram Setup <span class="text-sm font-normal text-surface-400">(optional — private channels only)</span></h1>
        <p class="mt-1 text-sm text-surface-400">Public channels work without Telegram credentials. Connect a Telegram account only if you want to read private/invite channels through MTProto.</p>
      </div>

      <!-- Step indicator -->
      <div class="mb-6 flex items-center justify-center gap-2">
        <template v-for="(s, i) in steps" :key="s">
          <div
            class="h-1.5 flex-1 rounded-full transition-colors"
            :class="i < progress ? 'bg-accent' : 'bg-surface-700'"
          ></div>
          <Icon v-if="i < steps.length - 1" name="chevronLeft" :size="14" class="text-surface-600" />
        </template>
      </div>

      <div v-if="error" role="alert" class="mb-4 rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-300">
        {{ error }}
      </div>

      <Card bordered class="p-6">
        <!-- Step 1: API credentials -->
        <div v-if="step === 'credentials'">
          <h2 class="text-sm font-semibold text-surface-200">1. Telegram API credentials</h2>
          <p class="mt-1 text-xs text-surface-400">
            Get API ID and API Hash at
            <a href="https://my.telegram.org/apps" target="_blank" rel="noopener noreferrer" class="text-accent hover:underline">
              my.telegram.org/apps
            </a>
          </p>

          <div v-if="showApiFields" class="mt-4 space-y-3">
            <Input v-model="apiId" type="number" label="API ID" placeholder="123456" />
            <Input v-model="apiHash" label="API Hash" placeholder="abcdef1234567890..." />
          </div>

          <div v-if="configured && !showApiFields" class="mt-4">
            <Badge variant="success">API credentials already configured.</Badge>
          </div>

          <div class="mt-6">
            <Button
              v-if="showApiFields"
              class="w-full"
              :loading="loading"
              :disabled="!apiId || !apiHash"
              @click="saveCredentials"
            >
              {{ loading ? "Saving…" : "Save API credentials" }}
            </Button>
            <Button v-else class="w-full" :loading="loading" @click="step = 'phone'">Continue</Button>
          </div>
        </div>

        <!-- Step 2: Phone number -->
        <div v-else-if="step === 'phone'" class="space-y-4">
          <h2 class="text-sm font-semibold text-surface-200">2. Phone number</h2>
          <p class="text-xs text-surface-400">Enter your phone number with country code.</p>
          <Input v-model="phone" type="text" label="Phone number" placeholder="+989123456789" />
          <div class="flex justify-between gap-3 pt-2">
            <Button variant="outline" @click="step = 'credentials'">Back</Button>
            <Button :loading="loading" :disabled="!phone" @click="sendCode">
              {{ loading ? "Sending…" : "Send code" }}
            </Button>
          </div>
        </div>

        <!-- Step 3: Code -->
        <div v-else-if="step === 'code'" class="space-y-4">
          <h2 class="text-sm font-semibold text-surface-200">3. Verification code</h2>
          <p class="text-xs text-surface-400">Enter the code Telegram sent to {{ phone }}.</p>
          <Input v-model="code" type="text" label="Code" placeholder="12345" />
          <div class="flex justify-between gap-3 pt-2">
            <Button variant="outline" @click="step = 'phone'">Back</Button>
            <Button :loading="loading" :disabled="!code" @click="verifyCode">
              {{ loading ? "Verifying…" : "Verify code" }}
            </Button>
          </div>
        </div>

        <!-- Step 4: 2FA password -->
        <div v-else-if="step === 'password'" class="space-y-4">
          <h2 class="text-sm font-semibold text-surface-200">4. Two-step verification</h2>
          <p class="text-xs text-surface-400">Enter your Telegram 2FA password.</p>
          <Input v-model="password" type="password" label="Password" placeholder="••••••••" />
          <div class="flex justify-between gap-3 pt-2">
            <Button variant="outline" @click="step = 'phone'">Back</Button>
            <Button :loading="loading" :disabled="!password" @click="verifyPassword">
              {{ loading ? "Verifying…" : "Verify password" }}
            </Button>
          </div>
        </div>

        <!-- Done -->
        <div v-else class="py-6 text-center">
          <div class="mx-auto mb-4 grid h-12 w-12 place-items-center rounded-full bg-green-500 text-xl font-bold text-white">
            <Icon name="check" :size="24" />
          </div>
          <h2 class="text-sm font-semibold text-surface-200">Connected!</h2>
          <p class="mt-1 text-xs text-surface-400">TelegramFeed is now connected to your Telegram account.</p>
          <Button class="mt-6 w-full" @click="finish">Continue to Channels</Button>
        </div>
      </Card>

      <p class="mt-6 text-center text-xs text-surface-500">
        API credentials are stored in the application database and are never shown in logs or API responses.
        This step is optional and only required for private channels.
      </p>
    </div>
  </div>
</template>
