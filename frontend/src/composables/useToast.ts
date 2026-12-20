import { ref } from "vue"

const message = ref("")
const visible = ref(false)
let timer: ReturnType<typeof setTimeout> | null = null

export function useToast() {
  function show(next: string, duration = 1600) {
    message.value = next
    visible.value = true
    if (timer) clearTimeout(timer)
    timer = setTimeout(() => {
      visible.value = false
      timer = null
    }, duration)
  }

  function hide() {
    visible.value = false
    if (timer) clearTimeout(timer)
    timer = null
  }

  return { message, visible, show, hide }
}