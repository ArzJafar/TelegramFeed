<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue"
import { useI18n } from "vue-i18n"
import { api, type Channel, type Category, type Post } from "@/api/client"
import { useFeedStore } from "@/stores/feed"
import { useUiStore, type ReaderFont, type ReaderSize, type ThemeMode } from "@/stores/ui"
import BaseSelect from "@/components/base/BaseSelect.vue"
import BaseSwitch from "@/components/base/BaseSwitch.vue"
import BaseDialog from "@/components/base/BaseDialog.vue"
import Icon from "@/components/Icon.vue"
import MediaLightbox from "@/components/MediaLightbox.vue"
import RichText from "@/components/ui/RichText.vue"
import { formatJalaliDate, formatNumber, formatTime } from "@/utils/format"
import { mediaUrlFor, postMediaList, safeAvatarUrl } from "@/utils/media"
import { derivePostContent, type DerivedPostContent } from "@/utils/postContent"

type ViewMode = "all" | "unread" | "bookmarked"

const { t } = useI18n()
const ui = useUiStore()
const feed = useFeedStore()

const channels = ref<Channel[]>([])
const categories = ref<Category[]>([])
const metaLoading = ref(true)
const metaError = ref<string | null>(null)

const view = ref<ViewMode>("all")
const channelId = ref<number | null>(null)
const categoryId = ref<number | null>(null)
const selectedKey = ref<string | null>(null)

const showHelp = ref(false)
const showAppearance = ref(false)
const showProvenanceNotes = ref(false)
const lightboxOpen = ref(false)
const lightboxIndex = ref(0)

const lightboxLabels = computed(() => ({
  title: t("mediaLightbox.title"),
  previous: t("mediaLightbox.previous"),
  next: t("mediaLightbox.next"),
  close: t("mediaLightbox.close"),
  unable: t("mediaLightbox.unable"),
  loading: t("mediaLightbox.loading"),
}))

const postKey = (p: Post) => `${p.channel_id}:${p.message_id}`

const channelMap = computed(() => new Map(channels.value.map((c) => [c.id, c])))
const categoryMap = computed(() => new Map(categories.value.map((c) => [c.id, c])))

const categoryForPost = (post: Post): string => {
  const channel = channelMap.value.get(post.channel_id)
  if (channel?.category_id != null) {
    return categoryMap.value.get(channel.category_id)?.name ?? ""
  }
  return post.channel.category_name ?? ""
}

const filteredItems = computed(() => {
  const q = (feed.search || "").trim().toLowerCase()
  return feed.items.filter((post) => {
    if (channelId.value != null && post.channel_id !== channelId.value) return false
    if (categoryId.value != null) {
      const channel = channelMap.value.get(post.channel_id)
      if (channel?.category_id !== categoryId.value) return false
    }
    if (view.value === "unread" && post.is_read) return false
    if (view.value === "bookmarked" && !post.is_bookmarked) return false
    if (q) {
      const hay = `${post.channel.title} ${post.content}`.toLowerCase()
      if (!hay.includes(q)) return false
    }
    return true
  })
})

const selectedPost = computed<Post | null>(() => {
  if (!filteredItems.value.length) return null
  return (
    filteredItems.value.find((p) => postKey(p) === selectedKey.value) ??
    filteredItems.value[0] ??
    null
  )
})

const selectedDerived = computed<DerivedPostContent | null>(() =>
  selectedPost.value ? derivePostContent(selectedPost.value.content) : null,
)

const deriveCache = new Map<string, DerivedPostContent>()
function derivedFor(post: Post): DerivedPostContent {
  const cached = deriveCache.get(post.content)
  if (cached) return cached
  const result = derivePostContent(post.content)
  deriveCache.set(post.content, result)
  return result
}

const channelUnread = (id: number) =>
  feed.items.filter((p) => p.channel_id === id && !p.is_read).length

const categoryUnread = (id: number) =>
  feed.items.filter((p) => {
    const channel = channelMap.value.get(p.channel_id)
    return channel?.category_id === id && !p.is_read
  }).length

const totalUnread = computed(() => feed.items.filter((p) => !p.is_read).length)
const totalBookmarked = computed(() => feed.items.filter((p) => p.is_bookmarked).length)

const selectedMedia = computed(() => (selectedPost.value ? postMediaList(selectedPost.value) : []))
const selectedImages = computed(() =>
  selectedMedia.value
    .map((m) => ({
      src: mediaUrlFor(m),
      alt: m.original_name ? m.original_name : t("sample.mediaOnly"),
      type: m.mime_type ?? undefined,
    }))
    .filter((m) => m.src),
)

const avatarFor = (post: Post): string | undefined => {
  const channel = channelMap.value.get(post.channel_id)
  return safeAvatarUrl(channel?.avatar_url)
}

const initialFor = (title: string) => [...(title || "?")][0] ?? "?"

const viewOptions = computed(() => [
  { value: "all", label: t("sample.all") },
  { value: "unread", label: t("sample.unread") },
  { value: "bookmarked", label: t("sample.bookmarked") },
])

const styleOptions = computed(() => [
  { value: "a", label: t("style.a") },
  { value: "b", label: t("style.b") },
])

const themeOptions = computed(() => [
  { value: "light", label: t("common.light") },
  { value: "dark", label: t("common.dark") },
  { value: "system", label: t("common.system") },
])

const localeOptions = computed(() => [
  { value: "fa", label: t("common.persian") },
  { value: "en", label: t("common.english") },
])

const fontOptions = computed(() => [
  { value: "naskh", label: t("common.fontNaskh") },
  { value: "estedad", label: t("common.fontEstedad") },
  { value: "vazirmatn", label: t("common.fontVazirmatn") },
])

const sizeOptions = computed(() => [
  { value: "sm", label: t("common.sizeSmall") },
  { value: "md", label: t("common.sizeMedium") },
  { value: "lg", label: t("common.sizeLarge") },
  { value: "xl", label: t("common.sizeXLarge") },
])

const styleSwitchValue = computed({
  get: () => ui.style === "b",
  set: (value: boolean) => ui.setStyle(value ? "b" : "a"),
})

const mediaCountLabel = computed(() => {
  const count = selectedMedia.value.length
  if (!count) return ""
  return count === 1
    ? t("sample.oneImage")
    : t("sample.imageCount", { count: formatNumber(count, ui.locale) })
})

const publishDate = computed(() => {
  if (!selectedPost.value) return ""
  const locale = ui.locale
  return formatJalaliDate(selectedPost.value.sent_at, locale, {
    year: "numeric",
    month: "long",
    day: "numeric",
  })
})

const publishDateTime = computed(() => {
  if (!selectedPost.value) return ""
  return `${publishDate.value} · ${formatTime(selectedPost.value.sent_at, ui.locale)}`
})

const activeFilterLabel = computed(() => {
  if (channelId.value != null) {
    return channelMap.value.get(channelId.value)?.title ?? t("sample.allChannels")
  }
  if (categoryId.value != null) {
    return categoryMap.value.get(categoryId.value)?.name ?? t("sample.allCategories")
  }
  if (view.value === "unread") return t("sample.unread")
  if (view.value === "bookmarked") return t("sample.bookmarked")
  return t("sample.all")
})

function selectChannel(id: number | null) {
  channelId.value = id
  categoryId.value = null
  selectedKey.value = null
}

function selectCategory(id: number | null) {
  categoryId.value = id
  channelId.value = null
  selectedKey.value = null
}

function selectView(next: ViewMode) {
  view.value = next
  selectedKey.value = null
}

function selectPost(post: Post) {
  selectedKey.value = postKey(post)
}

function openLightbox(index: number) {
  lightboxIndex.value = index
  lightboxOpen.value = true
}

async function refresh() {
  metaError.value = null
  feed.page_size = 100
  feed.page = 1
  feed.is_read = undefined
  feed.bookmarked = undefined
  try {
    await feed.fetchFeed()
    if (!selectedKey.value && filteredItems.value[0]) {
      selectedKey.value = postKey(filteredItems.value[0])
    }
  } catch {
    metaError.value = t("sample.errorTitle")
  }
}

async function loadAll() {
  metaLoading.value = true
  metaError.value = null
  try {
    const [chs, cats] = await Promise.all([api.channels(), api.categories()])
    channels.value = chs
    categories.value = cats
  } catch {
    metaError.value = t("sample.errorTitle")
  } finally {
    metaLoading.value = false
  }
  await refresh()
  if (feed.items[0]) selectedKey.value = postKey(feed.items[0])
}

async function toggleBookmark(post: Post) {
  try {
    if (post.is_bookmarked) {
      await api.unbookmark(post.channel_id, post.message_id)
    } else {
      await api.bookmark(post.channel_id, post.message_id)
    }
    await refresh()
  } catch {
    metaError.value = t("sample.errorTitle")
  }
}

async function toggleRead(post: Post) {
  try {
    await api.markRead(
      [{ channel_id: post.channel_id, message_id: post.message_id }],
      !post.is_read,
    )
    await refresh()
  } catch {
    metaError.value = t("sample.errorTitle")
  }
}

watch(
  () => ui.style,
  () => {
    // Selection and filters live in component/store state and survive style changes.
    if (!selectedKey.value && selectedPost.value) selectedKey.value = postKey(selectedPost.value)
  },
)

onMounted(loadAll)
</script>

<template>
  <div class="sample-page tf-app" :data-locale="ui.locale">
    <a class="sample-skip" href="#sample-main">{{ t("sample.skipToContent") }}</a>

    <header class="sample-head">
      <div class="sample-head-brand">
        <span class="sample-logo" aria-hidden="true">
          <Icon name="logo" :size="22" />
        </span>
        <div>
          <p class="sample-eyebrow">{{ t("sample.eyebrow") }}</p>
          <h1>{{ t("sample.title") }}</h1>
        </div>
      </div>
      <p class="sample-desc">{{ t("sample.description") }}</p>
      <div class="sample-head-actions">
        <button type="button" class="tf-btn" @click="showHelp = true">
          <Icon name="alert" :size="16" />
          {{ t("sample.provenanceOpen") }}
        </button>
        <button type="button" class="tf-btn" @click="showAppearance = true">
          <Icon name="settings" :size="16" />
          {{ t("common.appearance") }}
        </button>
      </div>
    </header>

    <div v-if="metaError" class="sample-alert" role="alert">
      <Icon name="alert" :size="18" />
      <span>{{ metaError }}</span>
      <button type="button" class="tf-btn tf-btn--ghost" @click="loadAll">
        {{ t("common.retry") }}
      </button>
    </div>

    <div class="sample-layout">
      <aside class="sample-sidebar" :aria-label="t('sample.sidebarLabel')">
        <section class="sample-panel">
          <h2 class="sample-panel-title">{{ t("sample.controls") }}</h2>
          <p class="sample-hint">{{ t("sample.controlsHint") }}</p>
          <div class="sample-controls">
            <BaseSelect
              :model-value="ui.style"
              :options="styleOptions"
              :label="t('common.style')"
              :hint="ui.style === 'b' ? t('style.bHint') : t('style.aHint')"
              @update:model-value="ui.setStyle($event as 'a' | 'b')"
            />
            <BaseSwitch v-model="styleSwitchValue" :label="t('sample.switchStyle')" />
            <BaseSelect
              :model-value="ui.themeMode"
              :options="themeOptions"
              :label="t('common.theme')"
              @update:model-value="ui.setThemeMode($event as ThemeMode)"
            />
            <BaseSelect
              :model-value="ui.locale"
              :options="localeOptions"
              :label="t('common.language')"
              @update:model-value="ui.setLocale($event as 'fa' | 'en')"
            />
            <BaseSelect
              :model-value="ui.readerFont"
              :options="fontOptions"
              :label="t('common.readerFont')"
              @update:model-value="ui.setReaderFont($event as ReaderFont)"
            />
            <BaseSelect
              :model-value="ui.readerSize"
              :options="sizeOptions"
              :label="t('common.readerSize')"
              @update:model-value="ui.setReaderSize($event as ReaderSize)"
            />
            <BaseSwitch v-model="showProvenanceNotes" :label="t('sample.provenanceOpen')" />
          </div>
          <dl class="sample-state">
            <div>
              <dt>{{ t("sample.styleState") }}</dt>
              <dd>{{ ui.style === "b" ? t("style.b") : t("style.a") }}</dd>
            </div>
            <div>
              <dt>{{ t("sample.filterState") }}</dt>
              <dd>{{ activeFilterLabel }}</dd>
            </div>
            <div>
              <dt>{{ t("sample.selectedPost") }}</dt>
              <dd class="sample-state-key">{{ selectedPost ? postKey(selectedPost) : "—" }}</dd>
            </div>
          </dl>
          <p class="sample-hint">{{ t("sample.stylePreserved") }}</p>
        </section>

        <nav class="sample-panel" :aria-label="t('sample.views')">
          <h2 class="sample-panel-title">{{ t("sample.views") }}</h2>
          <ul class="sample-nav">
            <li>
              <button
                type="button"
                class="sample-nav-row"
                :aria-pressed="view === 'all'"
                :class="{ 'is-active': view === 'all' }"
                @click="selectView('all')"
              >
                <span>{{ t("sample.all") }}</span>
                <span class="sample-count">{{ formatNumber(filteredItems.length, ui.locale) }}</span>
              </button>
            </li>
            <li>
              <button
                type="button"
                class="sample-nav-row"
                :aria-pressed="view === 'unread'"
                :class="{ 'is-active': view === 'unread' }"
                @click="selectView('unread')"
              >
                <span>{{ t("sample.unread") }}</span>
                <span class="sample-count">{{ formatNumber(totalUnread, ui.locale) }}</span>
              </button>
            </li>
            <li>
              <button
                type="button"
                class="sample-nav-row"
                :aria-pressed="view === 'bookmarked'"
                :class="{ 'is-active': view === 'bookmarked' }"
                @click="selectView('bookmarked')"
              >
                <span>{{ t("sample.bookmarked") }}</span>
                <span class="sample-count">{{ formatNumber(totalBookmarked, ui.locale) }}</span>
              </button>
            </li>
          </ul>
        </nav>

        <nav class="sample-panel" :aria-label="t('sample.channels')">
          <h2 class="sample-panel-title">{{ t("sample.channels") }}</h2>
          <ul class="sample-nav">
            <li>
              <button
                type="button"
                class="sample-nav-row"
                :aria-pressed="channelId === null"
                :class="{ 'is-active': channelId === null }"
                @click="selectChannel(null)"
              >
                <span>{{ t("sample.allChannels") }}</span>
                <span class="sample-count">{{ formatNumber(feed.total, ui.locale) }}</span>
              </button>
            </li>
            <li v-for="channel in channels" :key="channel.id">
              <button
                type="button"
                class="sample-nav-row"
                :aria-pressed="channelId === channel.id"
                :class="{ 'is-active': channelId === channel.id }"
                @click="selectChannel(channel.id)"
              >
                <span class="sample-nav-label">
                  <img
                    v-if="safeAvatarUrl(channel.avatar_url)"
                    :src="safeAvatarUrl(channel.avatar_url)"
                    alt=""
                    width="20"
                    height="20"
                  />
                  <span v-else class="sample-avatar-dot" aria-hidden="true">
                    {{ initialFor(channel.title) }}
                  </span>
                  <span class="sample-truncate">{{ channel.title }}</span>
                </span>
                <span v-if="channelUnread(channel.id)" class="sample-count sample-count--unread">
                  {{ formatNumber(channelUnread(channel.id), ui.locale) }}
                </span>
              </button>
            </li>
          </ul>
        </nav>

        <nav class="sample-panel" :aria-label="t('sample.categories')">
          <h2 class="sample-panel-title">{{ t("sample.categories") }}</h2>
          <ul class="sample-nav">
            <li>
              <button
                type="button"
                class="sample-nav-row"
                :aria-pressed="categoryId === null"
                :class="{ 'is-active': categoryId === null }"
                @click="selectCategory(null)"
              >
                <span>{{ t("sample.allCategories") }}</span>
              </button>
            </li>
            <li v-for="cat in categories" :key="cat.id">
              <button
                type="button"
                class="sample-nav-row"
                :aria-pressed="categoryId === cat.id"
                :class="{ 'is-active': categoryId === cat.id }"
                @click="selectCategory(cat.id)"
              >
                <span class="sample-truncate">{{ cat.name }}</span>
                <span v-if="categoryUnread(cat.id)" class="sample-count sample-count--unread">
                  {{ formatNumber(categoryUnread(cat.id), ui.locale) }}
                </span>
              </button>
            </li>
          </ul>
        </nav>
      </aside>

      <section class="sample-timeline" :aria-label="t('sample.timelineLabel')">
        <header class="sample-col-head">
          <h2>{{ activeFilterLabel }}</h2>
          <span class="sample-count">{{ t("sample.loadedCount", { count: formatNumber(filteredItems.length, ui.locale) }) }}</span>
        </header>

        <div v-if="metaLoading || feed.loading" class="sample-skeleton" aria-busy="true">
          <span v-for="n in 4" :key="n" class="sample-skeleton-row" />
        </div>

        <div v-else-if="!filteredItems.length" class="sample-empty">
          <Icon name="feed" :size="32" />
          <strong>{{ t("sample.emptyTitle") }}</strong>
          <p>{{ t("sample.emptyBody") }}</p>
        </div>

        <ul v-else class="sample-list">
          <li v-for="post in filteredItems" :key="postKey(post)">
            <button
              type="button"
              class="sample-item"
              :class="{ 'is-selected': selectedPost && postKey(post) === postKey(selectedPost) }"
              :aria-current="selectedPost && postKey(post) === postKey(selectedPost) ? 'true' : undefined"
              @click="selectPost(post)"
            >
              <span class="sample-item-meta">
                <span class="sample-item-channel">
                  <img v-if="avatarFor(post)" :src="avatarFor(post)" alt="" width="18" height="18" />
                  <span v-else class="sample-avatar-dot sample-avatar-dot--sm" aria-hidden="true">
                    {{ initialFor(post.channel.title) }}
                  </span>
                  <span class="sample-truncate">{{ post.channel.title }}</span>
                </span>
                <span class="sample-item-date">
                  {{ formatJalaliDate(post.sent_at, ui.locale, { month: "short", day: "numeric" }) }}
                </span>
              </span>
              <span v-if="post.is_bookmarked || !post.is_read" class="sample-item-flags">
                <span v-if="!post.is_read" class="sample-flag sample-flag--fresh">{{ t("post.unread") }}</span>
                <span v-if="post.is_bookmarked" class="sample-flag sample-flag--marked">{{ t("post.bookmarked") }}</span>
              </span>
              <template v-if="derivedFor(post).title">
                <span class="sample-item-title">{{ derivedFor(post).title }}</span>
                <span v-if="derivedFor(post).previewText" class="sample-item-excerpt">
                  {{ derivedFor(post).previewText }}
                </span>
              </template>
              <template v-else-if="derivedFor(post).previewText">
                <span class="sample-item-excerpt sample-item-excerpt--lead">
                  {{ derivedFor(post).previewText }}
                </span>
              </template>
              <span v-else class="sample-item-media-label">
                <Icon name="image" :size="14" />
                {{ t("sample.mediaOnly") }}
              </span>
              <span v-if="postMediaList(post).length" class="sample-item-media-flag">
                <Icon name="image" :size="13" />
                {{ formatNumber(postMediaList(post).length, ui.locale) }}
              </span>
            </button>
          </li>
        </ul>
      </section>

      <section id="sample-main" class="sample-reader" :aria-label="t('sample.readerLabel')" tabindex="-1">
        <div v-if="!selectedPost || !selectedDerived" class="sample-empty sample-empty--reader">
          <Icon name="bookmark" :size="34" />
          <strong>{{ t("sample.readerEmpty") }}</strong>
        </div>

        <article v-else class="sample-article">
          <header class="sample-article-head">
            <div class="sample-kicker">
              <img v-if="avatarFor(selectedPost)" :src="avatarFor(selectedPost)" alt="" width="24" height="24" />
              <span v-else class="sample-avatar-dot" aria-hidden="true">
                {{ initialFor(selectedPost.channel.title) }}
              </span>
              <strong>{{ selectedPost.channel.title }}</strong>
              <span v-if="categoryForPost(selectedPost)" class="sample-kicker-cat">
                {{ categoryForPost(selectedPost) }}
              </span>
            </div>
            <div class="sample-article-dates">
              <time :datetime="selectedPost.sent_at" :title="t('sample.dateLabel')">
                {{ publishDateTime }}
              </time>
              <span v-if="formatNumber(selectedPost.views, ui.locale)" class="sample-views">
                <Icon name="eye" :size="14" />
                {{ formatNumber(selectedPost.views, ui.locale) }}
              </span>
            </div>
            <h2 v-if="selectedDerived.title" class="sample-article-title">
              {{ selectedDerived.title }}
            </h2>
            <div v-if="showProvenanceNotes" class="sample-provenance-note">
              <Icon name="alert" :size="15" />
              <span>{{ selectedDerived.title ? t("sample.provenanceRuleTitle") : t("sample.provenanceRuleBody") }}</span>
            </div>
          </header>

          <div v-if="selectedImages.length" class="sample-media">
            <button
              v-for="(item, index) in selectedImages"
              :key="item.src"
              type="button"
              class="sample-media-thumb"
              :class="{ 'sample-media-thumb--single': selectedImages.length === 1 }"
              :aria-label="`${t('sample.mediaOnly')} ${index + 1}`"
              @click="openLightbox(index)"
            >
              <img :src="item.src" :alt="item.alt" loading="lazy" />
            </button>
            <p v-if="!selectedDerived.hasText" class="sample-media-caption">
              <Icon name="image" :size="15" />
              {{ mediaCountLabel || t("sample.mediaOnly") }}
            </p>
          </div>

          <div v-if="selectedDerived.hasText" class="sample-body">
            <RichText
              v-for="(block, index) in selectedDerived.body"
              :key="index"
              class="tf-read tf-prose sample-block"
              :content="block.html"
            />
          </div>

          <footer class="sample-article-actions">
            <button
              type="button"
              class="tf-btn"
              :aria-pressed="selectedPost.is_read"
              @click="toggleRead(selectedPost)"
            >
              <Icon :name="selectedPost.is_read ? 'check' : 'eye'" :size="16" />
              {{ selectedPost.is_read ? t("common.markedRead") : t("common.markRead") }}
            </button>
            <button
              type="button"
              class="tf-btn"
              :class="{ 'sample-btn--bookmarked': selectedPost.is_bookmarked }"
              :aria-pressed="selectedPost.is_bookmarked"
              @click="toggleBookmark(selectedPost)"
            >
              <Icon name="bookmark" :size="16" />
              {{ selectedPost.is_bookmarked ? t("common.unbookmark") : t("common.bookmark") }}
            </button>
            <a
              v-if="selectedPost.tg_link"
              class="tf-btn tf-btn--primary"
              :href="selectedPost.tg_link"
              target="_blank"
              rel="noopener noreferrer"
            >
              <Icon name="external" :size="16" />
              {{ t("sample.openTelegram") }}
            </a>
          </footer>

          <p v-if="showProvenanceNotes && !selectedDerived.title" class="sample-source-foot">
            {{ t("sample.provenanceRuleBody") }}
          </p>
        </article>

        <p class="sample-footer-note">{{ t("sample.sampleFooter") }}</p>
      </section>
    </div>

    <BaseDialog
      v-model:open="showAppearance"
      :title="t('sample.appearanceDialogTitle')"
      :description="t('sample.appearanceDialogDesc')"
      size="sm"
    >
      <div class="sample-controls">
        <BaseSelect
          :model-value="ui.style"
          :options="styleOptions"
          :label="t('common.style')"
          :hint="ui.style === 'b' ? t('style.bHint') : t('style.aHint')"
          @update:model-value="ui.setStyle($event as 'a' | 'b')"
        />
        <BaseSelect
          :model-value="ui.themeMode"
          :options="themeOptions"
          :label="t('common.theme')"
          @update:model-value="ui.setThemeMode($event as ThemeMode)"
        />
        <BaseSelect
          :model-value="ui.locale"
          :options="localeOptions"
          :label="t('common.language')"
          @update:model-value="ui.setLocale($event as 'fa' | 'en')"
        />
        <BaseSelect
          :model-value="ui.readerFont"
          :options="fontOptions"
          :label="t('common.readerFont')"
          @update:model-value="ui.setReaderFont($event as ReaderFont)"
        />
        <BaseSelect
          :model-value="ui.readerSize"
          :options="sizeOptions"
          :label="t('common.readerSize')"
          @update:model-value="ui.setReaderSize($event as ReaderSize)"
        />
        <BaseSwitch v-model="showProvenanceNotes" :label="t('sample.provenanceOpen')" />
      </div>
    </BaseDialog>

    <BaseDialog
      v-model:open="showHelp"
      :title="t('sample.helpDialogTitle')"
      :description="t('sample.provenanceIntro')"
      size="md"
    >
      <div class="sample-provenance-help">
        <section>
          <h3>{{ t("sample.provenanceTitle") }}</h3>
          <p>{{ t("sample.provenanceRuleTitle") }}</p>
        </section>
        <section>
          <h3>{{ t("sample.provenanceRuleBody") }}</h3>
        </section>
        <section>
          <h3>{{ t("sample.provenanceRuleMedia") }}</h3>
        </section>
        <p class="sample-hint">{{ t("sample.stylePreserved") }}</p>
      </div>
      <template #footer>
        <button type="button" class="tf-btn tf-btn--primary" @click="showHelp = false">
          {{ t("sample.closeHelp") }}
        </button>
      </template>
    </BaseDialog>

    <MediaLightbox
      v-model:open="lightboxOpen"
      :items="selectedImages"
      :index="lightboxIndex"
      :labels="lightboxLabels"
      :locale="ui.locale"
    />
  </div>
</template>

<style scoped>
.sample-page {
  min-height: 100dvh;
  background: var(--paper);
  color: var(--ink);
  font-family: var(--font-ui);
  padding-bottom: 40px;
}
.sample-skip {
  position: absolute;
  inset-inline-start: 12px;
  inset-block-start: -60px;
  z-index: 100;
  padding: 8px 12px;
  background: var(--accent);
  color: var(--paper);
  border-radius: var(--radius-ui);
  font-size: 13px;
  transition: inset-block-start 140ms var(--ease);
}
.sample-skip:focus {
  inset-block-start: 12px;
}
.sample-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 16px 24px;
  padding: 20px 28px;
  border-bottom: 1px solid var(--line);
  background: var(--surface);
}
.sample-head-brand {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}
.sample-logo {
  width: 42px;
  height: 42px;
  flex: none;
  display: grid;
  place-items: center;
  border-radius: var(--radius-ui);
  background: var(--accent-wash);
  color: var(--accent-ink);
  border: 1px solid var(--accent-line);
}
.sample-eyebrow {
  margin: 0;
  font-size: 11px;
  color: var(--muted);
  letter-spacing: 0.02em;
  font-weight: 600;
}
.sample-head h1 {
  margin: 1px 0 0;
  font-family: var(--font-brand);
  font-size: 24px;
  line-height: 1.4;
  font-weight: 400;
  color: var(--ink);
}
.sample-desc {
  flex: 1 1 300px;
  margin: 0;
  font-size: 12.5px;
  line-height: 1.85;
  color: var(--muted);
  max-width: 62ch;
}
.sample-head-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.sample-alert {
  margin: 12px 28px 0;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 14px;
  border: 1px solid var(--accent-line);
  background: var(--danger-wash);
  color: var(--danger);
  font-size: 13px;
  border-radius: var(--radius-ui);
}
.sample-layout {
  display: grid;
  grid-template-columns: 264px minmax(300px, 372px) minmax(0, 1fr);
  gap: 0;
  max-width: 1560px;
  margin: 0 auto;
  align-items: start;
}
.sample-sidebar {
  padding: 18px 16px 24px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  border-inline-end: 1px solid var(--line);
  min-height: calc(100dvh - 84px);
  background: var(--paper-2);
}
.sample-panel {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
  padding: 13px 12px;
}
.sample-panel-title {
  margin: 0 0 4px;
  font-size: 12.5px;
  font-weight: 700;
  color: var(--ink);
}
.sample-hint {
  margin: 0;
  font-size: 11px;
  line-height: 1.8;
  color: var(--muted);
}
.sample-controls {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.sample-state {
  margin: 12px 0 8px;
  padding-top: 10px;
  border-top: 1px dashed var(--line);
  display: flex;
  flex-direction: column;
  gap: 5px;
  font-size: 11.5px;
}
.sample-state > div {
  display: flex;
  justify-content: space-between;
  gap: 8px;
}
.sample-state dt {
  color: var(--muted);
}
.sample-state dd {
  margin: 0;
  font-weight: 600;
  color: var(--ink-2);
  text-align: end;
}
.sample-state-key {
  direction: ltr;
  font-family: var(--font-mono);
  font-size: 10.5px;
}
.sample-nav {
  list-style: none;
  margin: 6px 0 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.sample-nav-row {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-height: 34px;
  padding: 5px 8px;
  border: 0;
  border-radius: var(--radius-ui);
  background: transparent;
  color: var(--ink-2);
  font-family: inherit;
  font-size: 12.5px;
  text-align: start;
  cursor: pointer;
  transition: background-color 120ms var(--ease), color 120ms var(--ease);
}
.sample-nav-row:hover {
  background: var(--paper-2);
  color: var(--ink);
}
.sample-nav-row.is-active {
  background: var(--accent-wash);
  color: var(--accent-ink);
  font-weight: 600;
}
.sample-nav-label {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
}
.sample-nav-label img,
.sample-avatar-dot {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  flex: none;
  object-fit: cover;
}
.sample-avatar-dot {
  display: inline-grid;
  place-items: center;
  background: var(--accent-wash);
  color: var(--accent-ink);
  font-size: 10px;
  font-weight: 700;
  border: 1px solid var(--accent-line);
}
.sample-avatar-dot--sm {
  width: 18px;
  height: 18px;
  font-size: 9px;
}
.sample-truncate {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  min-width: 0;
}
.sample-count {
  font-variant-numeric: tabular-nums;
  font-size: 11px;
  color: var(--muted);
  flex: none;
}
.sample-count--unread {
  min-width: 20px;
  height: 20px;
  display: inline-grid;
  place-items: center;
  padding: 0 5px;
  border-radius: 999px;
  background: var(--accent);
  color: var(--paper);
  font-size: 10px;
  font-weight: 700;
}
.sample-timeline {
  border-inline-end: 1px solid var(--line);
  min-height: calc(100dvh - 84px);
  padding: 14px 12px 24px;
  min-width: 0;
}
.sample-col-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
  padding: 2px 4px 10px;
}
.sample-col-head h2 {
  margin: 0;
  font-size: 14px;
  font-weight: 700;
}
.sample-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.sample-item {
  width: 100%;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px 8px;
  padding: 11px 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius-card);
  background: var(--surface);
  color: var(--ink);
  font-family: inherit;
  text-align: start;
  cursor: pointer;
  transition: border-color 120ms var(--ease), box-shadow 120ms var(--ease), background-color 120ms var(--ease);
}
.sample-item:hover {
  border-color: var(--line-strong);
}
.sample-item.is-selected {
  border-color: var(--accent);
  box-shadow: inset 3px 0 0 var(--accent);
  background: color-mix(in srgb, var(--accent-wash) 55%, var(--surface));
}
.sample-item-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  width: 100%;
  font-size: 11px;
  color: var(--muted);
}
.sample-item-channel {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  font-weight: 600;
  color: var(--ink-2);
}
.sample-item-channel img {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  object-fit: cover;
  flex: none;
}
.sample-item-date {
  flex: none;
  font-variant-numeric: tabular-nums;
}
.sample-item-flags {
  display: flex;
  gap: 5px;
  width: 100%;
}
.sample-flag {
  font-size: 10px;
  padding: 0 6px;
  border-radius: 999px;
  line-height: 1.8;
  font-weight: 600;
}
.sample-flag--fresh {
  background: var(--accent-wash);
  color: var(--accent-ink);
}
.sample-flag--marked {
  background: var(--bookmark-wash);
  color: var(--bookmark-ink);
}
.sample-item-title {
  width: 100%;
  font-size: 13.5px;
  font-weight: 700;
  line-height: 1.7;
  color: var(--ink);
}
.sample-item-excerpt {
  width: 100%;
  font-size: 12px;
  line-height: 1.85;
  color: var(--muted);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.sample-item-excerpt--lead {
  font-family: var(--reader-font-active);
  font-size: 12.5px;
  color: var(--ink-2);
  -webkit-line-clamp: 3;
}
.sample-item-media-label,
.sample-item-media-flag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: var(--muted);
}
.sample-skeleton {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.sample-skeleton-row {
  height: 92px;
  border-radius: var(--radius-card);
  border: 1px solid var(--line);
  background: var(--paper-2);
  animation: sample-pulse 1.3s ease-in-out infinite;
}
@keyframes sample-pulse {
  50% {
    opacity: 0.55;
  }
}
.sample-empty {
  min-height: 240px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 24px;
  text-align: center;
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.8;
}
.sample-empty strong {
  color: var(--ink-2);
  font-size: 14px;
}
.sample-empty p {
  margin: 0;
}
.sample-reader {
  padding: 24px clamp(18px, 4vw, 56px) 40px;
  min-width: 0;
  outline: none;
}
.sample-article {
  max-width: 72ch;
  margin: 0 auto;
}
.sample-article-head {
  padding-bottom: 16px;
  border-bottom: 1px solid var(--line);
  margin-bottom: 20px;
}
.sample-kicker {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 12px;
  color: var(--muted);
}
.sample-kicker img,
.sample-kicker .sample-avatar-dot {
  width: 24px;
  height: 24px;
}
.sample-kicker strong {
  color: var(--ink-2);
  font-weight: 700;
}
.sample-kicker-cat {
  padding-inline-start: 8px;
  border-inline-start: 1px solid var(--line);
}
.sample-article-dates {
  margin-top: 8px;
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  font-size: 11.5px;
  color: var(--muted);
}
.sample-views {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.sample-article-title {
  margin: 16px 0 0;
  font-family: var(--font-brand);
  font-size: clamp(24px, 3vw, 34px);
  font-weight: 400;
  line-height: 1.55;
  color: var(--ink);
  overflow-wrap: anywhere;
}
.sample-article-dek {
  margin: 8px 0 0;
  font-size: 14px;
  line-height: 1.9;
  color: var(--muted);
}
.sample-provenance-note {
  margin-top: 12px;
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 8px 10px;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius-ui);
  font-size: 11px;
  line-height: 1.8;
  color: var(--muted);
  background: var(--paper-2);
}
.sample-provenance-note :deep(svg) {
  flex: none;
  margin-top: 2px;
}
.sample-media {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  margin-bottom: 20px;
}
.sample-media-thumb {
  padding: 0;
  border: 1px solid var(--line);
  border-radius: var(--radius-media);
  overflow: hidden;
  background: var(--paper-2);
  cursor: zoom-in;
  aspect-ratio: 16 / 10;
  max-height: 460px;
}
.sample-media-thumb--single {
  grid-column: 1 / -1;
  aspect-ratio: auto;
  max-height: 460px;
  display: grid;
  place-items: center;
}
.sample-media-thumb img {
  width: 100%;
  height: 100%;
  object-fit: contain;
  display: block;
}
.sample-media-thumb--single img {
  max-height: 460px;
  width: auto;
  max-width: 100%;
}
.sample-media-caption {
  grid-column: 1 / -1;
  margin: 0;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--muted);
}
.sample-body {
  color: var(--ink);
}
.sample-block {
  margin: 0 0 0.7em;
}
.sample-block:last-child {
  margin-bottom: 0;
}
.sample-article-actions {
  margin-top: 26px;
  padding-top: 16px;
  border-top: 1px solid var(--line);
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.sample-btn--bookmarked {
  border-color: var(--bookmark);
  background: var(--bookmark-wash);
  color: var(--bookmark-ink);
}
.sample-source-foot {
  margin: 14px 0 0;
  font-size: 11px;
  color: var(--muted);
  line-height: 1.8;
}
.sample-footer-note {
  max-width: 72ch;
  margin: 28px auto 0;
  padding-top: 12px;
  border-top: 1px dashed var(--line);
  font-size: 11px;
  color: var(--muted);
  text-align: center;
}
.sample-provenance-help {
  display: flex;
  flex-direction: column;
  gap: 12px;
  font-size: 12.5px;
  line-height: 1.9;
  color: var(--ink-2);
}
.sample-provenance-help h3 {
  margin: 0 0 2px;
  font-size: 12.5px;
  color: var(--ink);
}
.sample-provenance-help p {
  margin: 0;
}

@media (max-width: 1080px) {
  .sample-layout {
    grid-template-columns: 232px minmax(0, 1fr);
  }
  .sample-timeline {
    border-inline-end: 0;
  }
  .sample-reader {
    grid-column: 1 / -1;
    border-top: 1px solid var(--line);
  }
}
@media (max-width: 720px) {
  .sample-head {
    padding: 16px;
  }
  .sample-head h1 {
    font-size: 21px;
  }
  .sample-layout {
    grid-template-columns: minmax(0, 1fr);
  }
  .sample-sidebar {
    min-height: 0;
    border-inline-end: 0;
    border-bottom: 1px solid var(--line);
    padding: 14px 12px;
  }
  .sample-timeline {
    min-height: 0;
    border-bottom: 1px solid var(--line);
  }
  .sample-reader {
    padding: 18px 16px 32px;
  }
  .sample-media {
    grid-template-columns: minmax(0, 1fr);
  }
  .sample-media-thumb {
    grid-column: 1 / -1;
  }
}
</style>
