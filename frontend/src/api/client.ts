export interface User {
  id: number
  username: string
  email: string | null
  role: string
  is_active: boolean
}

export interface Category {
  id: number
  name: string
  slug: string
  description: string | null
  user_id: number | null
  channel_count: number
  created_at: string
  updated_at: string
}

export interface Channel {
  id: number
  title: string
  username: string | null
  url: string | null
  category_id: number | null
  category_name: string | null
  description: string | null
  is_enabled: boolean
  sync_auto: boolean
  sync_history_limit: number
  last_sync_at: string | null
  last_sync_status: string | null
  last_sync_error: string | null
  synced_message_id: number | null
  avatar_url: string | null
  source?: string
}

export interface Media {
  file_id: string
  original_name: string | null
  mime_type: string | null
  size_bytes: number
  width: number | null
  height: number | null
  duration_sec: number | null
}

export interface Post {
  channel_id: number
  message_id: number
  grouped_id: string | null
  sent_at: string
  content: string
  content_preview: string
  media_type: string | null
  media: Media | null
  media_items?: Media[]
  media_list?: Media[]
  views: number
  forwards: number
  replies: number
  is_read: boolean
  is_bookmarked: boolean
  tg_link: string | null
  channel: {
    id: number
    title: string
    username: string | null
    category_name: string | null
    source?: string | null
  }
}

export interface FeedResponse {
  items: Post[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface Setting {
  key: string
  value: string | null
  description: string | null
  updated_at?: string
}

export interface MediaBackfillStatus {
  total: number
  pending: number
  processing: number
  downloaded: number
  failed: number
  unavailable: number
  retry_scheduled: number
  retryable: number
}

export interface MediaBackfillJob {
  id: number
  channel_id: number
  post_message_id: number
  status: string
  attempts: number
  max_attempts: number
  error: string | null
  run_after: string | null
  lease_until: string | null
  media_id: number | null
  created_at: string
  started_at: string | null
  finished_at: string | null
}

export interface SyncJob {
  id: number
  channel_id: number | null
  mode: string
  status: string
  requested_by: string | null
  error: string | null
  created_at: string
  started_at: string | null
  finished_at: string | null
}

export interface SyncStatus {
  channels: Channel[]
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

const API_BASE = import.meta.env.VITE_API_BASE || "/api/v1"

function authHeaders(): Record<string, string> {
  return { "Content-Type": "application/json" }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const resp = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: "include",
    headers: { ...authHeaders(), ...(init.headers || {}) },
  })
  if (resp.status === 204) {
    return {} as T
  }
  const isJson = resp.headers.get("content-type")?.includes("application/json")
  const body = isJson ? await resp.json() : null
  if (!resp.ok) {
    const msg = body?.error?.message || body?.detail || `Request failed: ${resp.status}`
    throw new ApiError(resp.status, msg)
  }
  return (body ?? {}) as T
}

export const api = {
  // Auth
  setup: (username: string, email: string | null, password: string) =>
    request<{ user: User }>("/auth/setup", { method: "POST", body: JSON.stringify({ username, email, password }) }),
  login: (username: string, password: string) =>
    request<{ user: User }>("/auth/login", { method: "POST", body: JSON.stringify({ username, password }) }),
  logout: () => request<{ detail: string }>("/auth/logout", { method: "POST" }),
  me: () => request<User>("/auth/me"),
  authStatus: () => request<{ setup_required: boolean }>("/auth/status"),

  // Users
  updateMe: (payload: { email?: string | null; password?: string }) =>
    request<User>("/auth/me", { method: "PATCH", body: JSON.stringify(payload) }),

  // Channels
  channels: () => request<Channel[]>("/channels"),
  createChannel: (payload: { username: string; category_id?: number | null; description?: string | null; sync_auto?: boolean; sync_history_limit?: number }) =>
    request<Channel>("/channels", { method: "POST", body: JSON.stringify(payload) }),
  updateChannel: (id: number, payload: Record<string, unknown>) =>
    request<Channel>(`/channels/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteChannel: (id: number) => request<void>(`/channels/${id}`, { method: "DELETE" }),
  syncChannel: (id: number) => request<Record<string, unknown>>(`/channels/${id}/sync`, { method: "POST" }),
  channelSyncStatus: (id: number) => request<Record<string, unknown>>(`/channels/${id}/sync-status`),

  // Categories
  categories: () => request<Category[]>("/categories"),
  createCategory: (payload: { name: string; slug: string; description?: string | null }) =>
    request<Category>("/categories", { method: "POST", body: JSON.stringify(payload) }),
  updateCategory: (id: number, payload: Record<string, unknown>) =>
    request<Category>(`/categories/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteCategory: (id: number) => request<void>(`/categories/${id}`, { method: "DELETE" }),

  // Feed
  feed: (params: Record<string, string | number | boolean | undefined>) => {
    const qs = new URLSearchParams()
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== "") qs.set(k, String(v))
    }
    const q = qs.toString()
    return request<FeedResponse>(`/feed${q ? `?${q}` : ""}`)
  },

  // Search
  search: (params: Record<string, string | number | undefined>) => {
    const qs = new URLSearchParams()
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== "") qs.set(k, String(v))
    }
    const q = qs.toString()
    return request<FeedResponse>(`/search${q ? `?${q}` : ""}`)
  },

  // Posts
  markRead: (posts: { channel_id: number; message_id: number }[], is_read: boolean) =>
    request<{ updated: number }>("/posts/read", { method: "PATCH", body: JSON.stringify({ posts, is_read }) }),
  bookmark: (channel_id: number, message_id: number) =>
    request<{ bookmarked: boolean }>("/posts/bookmark", { method: "POST", body: JSON.stringify({ channel_id, message_id }) }),
  unbookmark: (channel_id: number, message_id: number) =>
    request<{ bookmarked: boolean }>("/posts/bookmark", { method: "DELETE", body: JSON.stringify({ channel_id, message_id }) }),

  // Sync
  syncReconcile: () => request<{ status: string; message: string }>("/sync/reconcile", { method: "POST" }),
  syncStatus: () => request<SyncStatus>("/sync/status"),
  syncJobs: (limit = 20, status?: string) => {
    const qs = status ? `?limit=${limit}&status=${status}` : `?limit=${limit}`
    return request<SyncJob[]>(`/sync/jobs${qs}`)
  },

  // Media backfill
  mediaBackfillStatus: () => request<MediaBackfillStatus>("/media/backfill/status"),
  mediaBackfillJobs: (limit = 50) => {
    const qs = `?limit=${limit}`
    return request<MediaBackfillJob[]>(`/media/backfill/jobs${qs}`)
  },
  mediaBackfillTrigger: () =>
    request<{ status: string; new_jobs: number; message: string }>("/media/backfill", {
      method: "POST",
    }),

  // Telegram
  telegramStatus: () => request<{ configured: boolean; authorized: boolean; needs_phone: boolean; needs_code: boolean; needs_password: boolean }>("/telegram/status"),
  telegramSetup: (payload: { api_id: number; api_hash: string }) =>
    request<{ ok: boolean; detail?: string }>("/telegram/setup", { method: "POST", body: JSON.stringify(payload) }),
  telegramConnectStart: (payload: { phone: string }) =>
    request<{ ok: boolean; detail?: string }>("/telegram/connect/start", { method: "POST", body: JSON.stringify(payload) }),
  telegramConnectCode: (payload: { code: string }) =>
    request<{ ok: boolean; detail?: string }>("/telegram/connect/code", { method: "POST", body: JSON.stringify(payload) }),
  telegramConnectPassword: (payload: { password: string }) =>
    request<{ ok: boolean; detail?: string }>("/telegram/connect/password", { method: "POST", body: JSON.stringify(payload) }),
  telegramDisconnect: () =>
    request<{ ok: boolean; detail?: string }>("/telegram/disconnect", { method: "POST" }),

  // Settings
  settings: () => request<Setting[]>("/settings"),
  updateSetting: (key: string, value: string | null) =>
    request<Setting>(`/settings/${key}`, { method: "PATCH", body: JSON.stringify({ value }) }),
}
