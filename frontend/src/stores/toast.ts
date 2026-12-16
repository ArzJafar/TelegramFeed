import { defineStore } from "pinia"
import { ref } from "vue"

export interface Toast {
  id: number
  message: string
  type: "success" | "error" | "info"
}

export const useToastStore = defineStore("toast", () => {
  const toasts = ref<Toast[]>([])
  let nextId = 1

  function push(message: string, type: "success" | "error" | "info" = "info", timeoutMs = 3500) {
    const id = nextId++
    toasts.value.push({ id, message, type })
    if (timeoutMs > 0) {
      setTimeout(() => dismiss(id), timeoutMs)
    }
    return id
  }
  function dismiss(id: number) {
    toasts.value = toasts.value.filter((t) => t.id !== id)
  }
  function success(message: string) { return push(message, "success") }
  function error(message: string) { return push(message, "error", 6000) }
  function info(message: string) { return push(message, "info") }

  return { toasts, push, dismiss, success, error, info }
})
