<script setup lang="ts">
import { onMounted, ref } from "vue"
import { api, type Category } from "@/api/client"
import Card from "@/components/ui/Card.vue"
import Button from "@/components/ui/Button.vue"
import Input from "@/components/ui/Input.vue"
import Icon from "@/components/Icon.vue"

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
  if (!name.value.trim()) {
    error.value = "Enter a category name."
    return
  }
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
    error.value = e instanceof Error ? e.message : "Failed"
  }
}

async function remove(cat: Category) {
  if (!window.confirm(`Delete category "${cat.name}"? Channels will lose this category.`)) return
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
  <div class="mx-auto w-full max-w-4xl p-4 sm:p-6">
    <header class="mb-6">
      <h1 class="text-2xl font-semibold text-surface-100">Categories</h1>
      <p class="mt-1 text-sm text-surface-400">Group channels into topics for a cleaner feed.</p>
    </header>

    <Card bordered class="mb-6">
      <div class="text-sm font-medium text-surface-100">Create category</div>
      <div class="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Input v-model="name" label="Name" placeholder="Technology" @keyup.enter="create" />
        <Input v-model="slug" label="Slug" placeholder="technology" />
        <Input v-model="description" label="Description" placeholder="Optional" />
        <div class="flex items-end">
          <Button @click="create" :disabled="loading || !name.trim()">Create</Button>
        </div>
      </div>
      <p v-if="error" role="alert" class="mt-3 rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-300">{{ error }}</p>
    </Card>

    <div v-if="loading" class="space-y-2">
      <Card v-for="n in 3" :key="n" bordered>
        <div class="h-4 w-1/3 animate-pulse rounded bg-surface-800"></div>
      </Card>
    </div>

    <div v-else-if="!categories.length" class="rounded-card border border-dashed border-surface-700 p-12 text-center">
      <div class="mx-auto grid h-12 w-12 place-items-center rounded-full bg-surface-800 text-surface-400">
        <Icon name="folder" :size="24" />
      </div>
      <div class="mt-3 font-medium text-surface-200">No categories yet</div>
      <div class="mt-1 text-sm text-surface-400">Create a category to organize your channels.</div>
    </div>

    <ul v-else class="space-y-2">
      <Card
        v-for="cat in categories"
        :key="cat.id"
        bordered
        class="flex items-center justify-between gap-3 py-3"
        padding="sm"
      >
        <div class="min-w-0">
          <div class="flex items-center gap-2 font-medium text-surface-100">
            {{ cat.name }}
            <span class="text-xs font-normal text-surface-400">/{{ cat.slug }}</span>
          </div>
          <div class="mt-0.5 text-xs text-surface-400">
            {{ cat.channel_count }} channel{{ cat.channel_count === 1 ? "" : "s" }}
            <span v-if="cat.description" class="ml-2">· {{ cat.description }}</span>
          </div>
        </div>
        <Button variant="danger" size="sm" @click="remove(cat)">Delete</Button>
      </Card>
    </ul>
  </div>
</template>
