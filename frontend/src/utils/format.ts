export function formatNumber(value: number): string {
  return new Intl.NumberFormat(document.documentElement.dir === "rtl" ? "fa-IR" : "en-US").format(value)
}

export function formatRelative(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return ""
  const rtl = document.documentElement.dir === "rtl"
  const n = (v: number) => new Intl.NumberFormat(rtl ? "fa-IR" : "en-US").format(v)
  const diff = Date.now() - date.getTime()
  if (diff < 60_000) return rtl ? "اکنون" : "just now"
  if (diff < 3_600_000) return rtl ? `${n(Math.floor(diff / 60_000))} دقیقه پیش` : `${Math.floor(diff / 60_000)}m ago`
  if (diff < 86_400_000) return rtl ? `${n(Math.floor(diff / 3_600_000))} ساعت پیش` : `${Math.floor(diff / 3_600_000)}h ago`
  if (diff < 7 * 86_400_000) return rtl ? `${n(Math.floor(diff / 86_400_000))} روز پیش` : `${Math.floor(diff / 86_400_000)}d ago`
  return date.toLocaleDateString(rtl ? "fa-IR" : "en-US")
}