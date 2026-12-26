export type FeedViewMode = "all" | "unread" | "bookmarked"

export interface FeedCounts {
  total: number
  unread: number
  bookmarked: number
  channels: Record<number, number>
  categories: Record<number, number>
}
