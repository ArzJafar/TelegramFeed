<script setup lang="ts">
import { ref, computed } from "vue"
import { useRouter } from "vue-router"
import { api } from "@/api/client"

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
    if (authorized.value) {
      step.value = "done"
    } else if (needsPhone.value) {
      step.value = "credentials"
    } else if (needsCode.value) {
      step.value = "phone"
    } else if (needsPassword.value) {
      step.value = "password"
    } else {
      step.value = "credentials"
    }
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
    if (needsPassword.value) {
      step.value = "password"
    } else {
      step.value = "done"
      authorized.value = true
    }
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Invalid code"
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
  <div class="min-h-screen bg-surface-950 p-6">
    <div class="max-w-md mx-auto">
      <div class="mb-8 text-center">
        <div class="mx-auto mb-4 grid h-12 w-12 place-items-center rounded-xl bg-accent text-xl font-bold text-white">T</div>
        <h1 class="text-xl font-semibold">Telegram Setup</h1>
        <p class="mt-1 text-sm text-surface-400">Connect TelegramFeed to your Telegram account</p>
      </div>

      <div v-if="error" class="mb-4 rounded-lg bg-red-500/10 border border-red-500/30 px-4 py-3 text-sm text-red-300">{{ error }}</div>

      <div class="rounded-card border border-surface-800 bg-surface-900 p-6">

        <!-- Step 1: API credentials -->
        <div v-if="step === 'credentials'">
          <h2 class="text-sm font-semibold text-surface-300 mb-4">1. Telegram API credentials</h2>
          <p class="text-xs text-surface-500 mb-4">Get API ID and API Hash at <a href="https://my.telegram.org/apps" class="text-accent hover:underline">my.telegram.org/apps</a></p>

          <div v-if="showApiFields" class="space-y-3">
            <div>
              <label class="mb-1 block text-xs text-surface-400" for="api-id">API ID</label>
              <input id="api-id" v-model="apiId" type="number" placeholder="123456" class="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm" />
            </div>
            <div>
              <label class="mb-1 block text-xs text-surface-400" for="api-hash">API Hash</label>
              <input id="api-hash" v-model="apiHash" type="text" placeholder="abcdef1234567890..." class="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm" />
            </div>
          </div>

          <div v-if="configured && !showApiFields" class="mb-4 rounded-lg bg-green-500/10 px-3 py-2 text-sm text-green-300">
            API credentials already configured.
          </div>

          <div class="mt-6 flex items-center gap-3">
            <button v-if="showApiFields" @click="saveCredentials" :disabled="loading || !apiId || !apiHash" class="flex-1 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-dark disabled:opacity-50">
              {{ loading ? "Saving…" : "Save API credentials" }}
            </button>
            <button v-else @click="step = 'phone'" class="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-dark">Continue</button>
          </div>
        </div>

        <!-- Step 2: Phone number -->
        <div v-if="step === 'phone'" class="space-y-4">
          <h2 class="text-sm font-semibold text-surface-300 mb-4">2. Phone number</h2>
          <p class="text-xs text-surface-500 mb-4">Enter your phone number with country code.</p>
          <div>
            <label class="mb-1 block text-xs text-surface-400" for="phone">Phone number</label>
            <input id="phone" v-model="phone" type="text" placeholder="+989123456789" class="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm" />
          </div>
          <div class="mt-6 flex justify-between">
            <button @click="step = 'credentials'" class="rounded-lg border border-surface-700 px-4 py-2 text-sm text-surface-300 hover:bg-surface-800">Back</button>
            <button @click="sendCode" :disabled="loading || !phone" class="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-dark disabled:opacity-50">
              {{ loading ? "Sending…" : "Send code" }}
            </button>
          </div>
        </div>

        <!-- Step 3: Code -->
        <div v-if="step === 'code'" class="space-y-4">
          <h2 class="text-sm font-semibold text-surface-300 mb-4">3. Verification code</h2>
          <p class="text-xs text-surface-500 mb-4">Enter the code Telegram sent to {{ phone }}.</p>
          <div>
            <label class="mb-1 block text-xs text-surface-400" for="code">Code</label>
            <input id="code" v-model="code" type="text" maxlength="5" placeholder="12345" class="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm" />
          </div>
          <div class="mt-6 flex justify-between">
            <button @click="step = 'credentials'" class="rounded-lg border border-surface-700 px-4 py-2 text-sm text-surface-300 hover:bg-surface-800">Back</button>
            <button @click="verifyCode" :disabled="loading || !code" class="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-dark disabled:opacity-50">
              {{ loading ? "Verifying…" : "Verify code" }}
            </button>
          </div>
        </div>

        <!-- Step 4: 2FA password -->
        <div v-if="step === 'password'" class="space-y-4">
          <h2 class="text-sm font-semibold text-surface-300 mb-4">4. Two-step verification</h2>
          <p class="text-xs text-surface-500 mb-4">Enter your Telegram 2FA password.</p>
          <div>
            <label class="mb-1 block text-xs text-surface-400" for="password">Password</label>
            <input id="password" v-model="password" type="password" placeholder="••••••••" class="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm" />
          </div>
          <div class="mt-6 flex justify-between">
            <button @click="step = 'phone'" class="rounded-lg border border-surface-700 px-4 py-2 text-sm text-surface-300 hover:bg-surface-800">Back</button>
            <button @click="verifyPassword" :disabled="loading || !password" class="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-dark disabled:opacity-50">
              {{ loading ? "Verifying…" : "Verify password" }}
            </button>
          </div>
        </div>

        <!-- Done -->
        <div v-if="step === 'done'" class="text-center py-8">
          <div class="mx-auto mb-4 grid h-12 w-12 place-items-center rounded-full bg-green-500 text-white text-xl font-bold">✓</div>
          <h2 class="text-sm font-semibold text-surface-300">Connected!</h2>
          <p class="mt-1 text-xs text-surface-400">TelegramFeed is now connected to your Telegram account.</p>
          <button @click="finish" class="mt-6 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-dark">Continue to Channels</button>
        </div>

      </div>

      <p class="mt-6 text-xs text-center text-surface-500">
        API credentials are saved to .env (mode 600). They are never shown in logs or API responses.
      </p>
    </div>
  </div>
</template>
