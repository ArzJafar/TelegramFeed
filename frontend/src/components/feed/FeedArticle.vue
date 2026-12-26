<script setup lang="ts">
import { computed } from "vue"
import { useI18n } from "vue-i18n"
import type { Post } from "@/api/client"
import Icon from "@/components/Icon.vue"
import RichText from "@/components/ui/RichText.vue"
import FeedMedia from "@/components/feed/FeedMedia.vue"
import { useUiStore } from "@/stores/ui"
import { formatJalaliDate, formatNumber, formatTime } from "@/utils/format"
import { postMediaList, safeAvatarUrl } from "@/utils/media"
import { derivePostContent } from "@/utils/postContent"

const props = withDefaults(
  defineProps<{
    post: Post
    variant?: "article" | "sheet"
  }>(),
  { variant: "article" },
)

const { t } = useI18n()
const ui = useUiStore()

const derived = computed(() => derivePostContent(props.post.content))
const mediaCount = computed(() => postMediaList(props.post).length)
const initial = computed(() => [...(props.post.channel.title || "?")][0] ?? "?")

const channelAvatar = computed(() => {
  const raw = (props.post.channel as unknown as { avatar_url?: string | null })?.avatar_url
  return safeAvatarUrl(raw)
})

const publishDate = computed(() =>
  formatJalaliDate(props.post.sent_at, ui.locale, {
    year: "numeric",
    month: "long",
    day: "numeric",
  }),
)
const publishTime = computed(() => formatTime(props.post.sent_at, ui.locale))

const mediaSummary = computed(() => {
  const count = mediaCount.value
  if (!count) return t("common.textMessage")
  if (count === 1) return t("common.oneImage")
  return t("common.imagesCount", { count: formatNumber(count, ui.locale) })
})

const links = computed(() => {
  const raw = props.post.content || ""
  if (!raw || typeof DOMParser === "undefined") return []
  try {
    const doc = new DOMParser().parseFromString(raw, "text/html")
    const seen = new Set<string>()
    const out: Array<{ url: string; label: string }> = []
    doc.querySelectorAll("a[href]").forEach((anchor) => {
      const href = anchor.getAttribute("href")?.trim() ?? ""
      if (!/^https?:\/\//i.test(href) || seen.has(href)) return
      seen.add(href)
      const label = (anchor.textContent || "").replace(/\s+/g, " ").trim() || href
      out.push({ url: href, label })
    })
    return out
  } catch {
    return []
  }
})

const titleId = computed(() => (props.variant === "sheet" ? "sheet-title" : "art-title"))
</script>

<template>
  <article class="tf-article" :class="`tf-article--${variant}`">
    <header class="tf-article-head">
      <div class="tf-article-kicker">
        <img v-if="channelAvatar" :src="channelAvatar" alt="" width="24" height="24" />
        <span v-else class="tf-avatar-dot" aria-hidden="true">{{ initial }}</span>
        <b dir="auto">{{ post.channel.title }}</b>
        <template v-if="post.channel.category_name">
          <i aria-hidden="true">·</i><span>{{ post.channel.category_name }}</span>
        </template>
        <template v-if="!post.is_read">
          <i aria-hidden="true">·</i><span class="tf-fresh">{{ t("common.fresh") }}</span>
        </template>
      </div>

      <h2
        v-if="derived.title"
        :id="titleId"
        class="tf-article-title"
        tabindex="-1"
        dir="auto"
      >
        {{ derived.title }}
      </h2>

      <div class="tf-article-meta">
        <time :datetime="post.sent_at">{{ publishDate }} · {{ publishTime }}</time>
        <span class="tf-sep" aria-hidden="true">·</span>
        <span>{{ mediaSummary }}</span>
        <template v-if="post.views">
          <span class="tf-sep" aria-hidden="true">·</span>
          <span class="tf-views">
            <Icon name="eye" :size="14" />
            {{ formatNumber(post.views, ui.locale) }}
          </span>
        </template>
      </div>
    </header>

    <FeedMedia :post="post" :variant="variant" />

    <div v-if="derived.body.length" class="tf-article-body tf-read tf-prose" dir="auto">
      <RichText
        v-for="(block, index) in derived.body"
        :key="index"
        class="tf-article-block"
        :content="block.html"
      />
    </div>

    <div v-if="links.length" class="tf-article-links">
      <div class="tf-links-label">{{ t("feed.linksLabel") }}</div>
      <a
        v-for="link in links"
        :key="link.url"
        :href="link.url"
        target="_blank"
        rel="noopener noreferrer"
        dir="auto"
      >
        <Icon name="link" :size="14" />
        <span>{{ link.label }}</span>
      </a>
    </div>

    <footer class="tf-article-foot">
      <span>{{ t("feed.publishedIn", { channel: post.channel.title }) }}</span>
      <a
        v-if="post.tg_link"
        :href="post.tg_link"
        target="_blank"
        rel="noopener noreferrer"
      >
        <Icon name="external" :size="14" />
        {{ t("feed.viewInTelegram") }}
      </a>
    </footer>
  </article>
</template>
