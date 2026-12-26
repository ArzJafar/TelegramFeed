<script setup lang="ts">
import { onMounted, ref } from "vue"
import { useI18n } from "vue-i18n"
import { api, type Category } from "@/api/client"
import Icon from "@/components/Icon.vue"
import { useUiStore } from "@/stores/ui"
import { formatJalaliDate, formatNumber } from "@/utils/format"

const { t } = useI18n()
const ui = useUiStore()

const categories = ref<Category[]>([])
const name = ref("")
const slug = ref("")
const description = ref("")
const error = ref<string | null>(null)
const loading = ref(false)
const creating = ref(false)
const deletingId = ref<number | null>(null)

async function load() {
  loading.value = true
  error.value = null
  try {
    categories.value = await api.categories()
  } catch {
    error.value = t("categories.failedLoad")
  } finally {
    loading.value = false
  }
}

async function create() {
  error.value = null
  if (!name.value.trim()) {
    error.value = t("categories.nameRequired")
    return
  }
  creating.value = true
  try {
    await api.createCategory({
      name: name.value.trim(),
      slug: slug.value.trim() || name.value.trim().toLowerCase().replace(/\s+/g, "-"),
      description: description.value.trim() || null,
    })
    name.value = ""
    slug.value = ""
    description.value = ""
    await load()
  } catch (e) {
    error.value = e instanceof Error && e.message ? e.message : t("categories.failedCreate")
  } finally {
    creating.value = false
  }
}

async function remove(cat: Category) {
  if (!window.confirm(t("categories.deleteConfirm", { name: cat.name }))) return
  deletingId.value = cat.id
  error.value = null
  try {
    await api.deleteCategory(cat.id)
    await load()
  } catch {
    error.value = t("categories.failedDelete")
  } finally {
    deletingId.value = null
  }
}

function formatCreated(iso: string) {
  return formatJalaliDate(iso, ui.locale, { year: "numeric", month: "long", day: "numeric" })
}

onMounted(load)
</script>

<template>
  <div class="pg-page">
    <header class="pg-head">
      <div>
        <p class="pg-eyebrow">{{ t("nav.feed") }}</p>
        <h1>{{ t("categories.title") }}</h1>
        <p class="pg-sub">{{ t("categories.subtitle") }}</p>
      </div>
    </header>

    <section class="pg-card" aria-labelledby="create-category-title">
      <h2 id="create-category-title" class="pg-card-title">{{ t("categories.createTitle") }}</h2>
      <form class="pg-form-grid" @submit.prevent="create">
        <div class="pg-field">
          <label class="pg-label" for="category-name">{{ t("categories.nameLabel") }}</label>
          <input
            id="category-name"
            v-model="name"
            class="pg-input"
            type="text"
            :placeholder="t('categories.namePlaceholder')"
          />
        </div>
        <div class="pg-field">
          <label class="pg-label" for="category-slug">{{ t("categories.slugLabel") }}</label>
          <input
            id="category-slug"
            v-model="slug"
            class="pg-input"
            type="text"
            dir="ltr"
            :placeholder="t('categories.slugPlaceholder')"
          />
        </div>
        <div class="pg-field">
          <label class="pg-label" for="category-description">{{ t("categories.descriptionLabel") }}</label>
          <input
            id="category-description"
            v-model="description"
            class="pg-input"
            type="text"
            :placeholder="t('categories.descriptionPlaceholder')"
          />
        </div>
        <div class="pg-form-action">
          <button
            type="submit"
            class="pg-btn pg-btn-primary"
            :disabled="loading || creating || !name.trim()"
          >
            {{ creating ? t("categories.creating") : t("categories.createButton") }}
          </button>
        </div>
      </form>
      <p v-if="error" class="pg-alert" role="alert">{{ error }}</p>
    </section>

    <div v-if="loading" class="pg-list" aria-busy="true">
      <div v-for="n in 3" :key="n" class="pg-card pg-skeleton">
        <div class="pg-skeleton-line w-40" />
      </div>
    </div>

    <div v-else-if="!categories.length" class="pg-empty">
      <span class="pg-empty-mark" aria-hidden="true"><Icon name="folder" :size="24" /></span>
      <h2>{{ t("categories.emptyTitle") }}</h2>
      <p>{{ t("categories.emptyBody") }}</p>
    </div>

    <ul v-else class="pg-list">
      <li v-for="cat in categories" :key="cat.id" class="pg-card pg-row-card">
        <div class="pg-row-main">
          <div class="pg-row-title">
            <Icon name="folder" :size="17" />
            <span dir="auto">{{ cat.name }}</span>
            <span class="pg-slug" dir="ltr">/{{ cat.slug }}</span>
          </div>
          <div class="pg-row-meta">
            <span>{{ t("categories.channelCount", { count: formatNumber(cat.channel_count, ui.locale) }) }}</span>
            <span v-if="cat.description">· {{ cat.description }}</span>
            <span>· {{ formatCreated(cat.created_at) }}</span>
          </div>
        </div>
        <div class="pg-row-actions">
          <button
            type="button"
            class="pg-btn pg-btn-danger pg-btn-sm"
            :disabled="deletingId === cat.id"
            @click="remove(cat)"
          >
            <Icon name="trash" :size="15" />
            {{ t("common.delete") }}
          </button>
        </div>
      </li>
    </ul>
  </div>
</template>
