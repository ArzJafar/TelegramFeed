<script setup lang="ts">
import { onMounted, ref } from "vue"
import { api, type Category } from "@/api/client"

const categories = ref<Category[]>([])
const name = ref("")
const slug = ref("")
const description = ref("")
const error = ref<string | null>(null)
const loading = ref(false)

async function load() {
  loading.value = true
  error.value = null
  try {
    categories.value = await api.categories()
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Failed"
  } finally {
    loading.value = false
  }
}

async function create() {
  error.value = null
  try {
    await api.createCategory({ name: name.value, slug: slug.value || name.value.toLowerCase().replace(/\s+/g, "-"), description: description.value || null })
    name.value = ""
    slug.value = ""
    description.value = ""
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Failed"
  }
}

async function remove(cat: Category) {
  if (!confirm(`Delete category "${cat.name}"? Channels will lose this category.`)) return
  try {
    await api.deleteCategory(cat.id)
    await load()
  } catch (e) {
    error.value = e instanceof Error ? e.message : "Failed"
  }
}

onMounted(load)
</script>

<template>
  <div class="mx-auto max-w-4xl space-y-6 p-6">
    <h1 class="text-xl font-semibold">Categories</h1>

    <div class="rounded-card border border-surface-800 bg-surface-900 p-4">
      <div class="text-sm font-medium">Create category</div>
      <div class="mt-3 flex flex-wrap items-end gap-3">
        <div>
          <label class="mb-1 block text-xs text-surface-400">Name</label>
          <input v-model="name" placeholder="Technology" class="rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm" @keyup.enter="create" />
        </div>
        <div>
          <label class="mb-1 block text-xs text-surface-400">Slug</label>
          <input v-model="slug" placeholder="technology" class="rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm" />
        </div>
        <div>
          <label class="mb-1 block text-xs text-surface-400">Description</label>
          <input v-model="description" placeholder="Optional" class="rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm" />
        </div>
        <button @click="create" class="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-dark">Create</button>
      </div>
      <div v-if="error" class="mt-3 rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-300">{{ error }}</div>
    </div>

    <div v-if="loading" class="text-sm text-surface-400">Loading…</div>
    <div v-else-if="!categories.length" class="rounded-card border border-dashed border-surface-700 p-10 text-center text-surface-400">
      No categories yet.
    </div>
    <ul v-else class="space-y-2">
      <li v-for="cat in categories" :key="cat.id" class="flex items-center justify-between rounded-card border border-surface-800 bg-surface-900 px-4 py-3">
        <div>
          <div class="font-medium">{{ cat.name }}</div>
          <div class="text-xs text-surface-400">{{ cat.channel_count }} channel(s) · /{{ cat.slug }}</div>
        </div>
        <button @click="remove(cat)" class="rounded-lg border border-red-500/30 px-3 py-1.5 text-sm text-red-300 hover:bg-red-500/10">Delete</button>
      </li>
    </ul>
  </div>
</template>
