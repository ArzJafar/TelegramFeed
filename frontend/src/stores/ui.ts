import { defineStore } from "pinia"

export const useUiStore = defineStore("ui", {
  state: () => ({
    theme: (document.documentElement.dataset.theme === "dark" ? "dark" : "light") as "dark" | "light",
    dir: (document.documentElement.dir === "ltr" ? "ltr" : "rtl") as "rtl" | "ltr",
    paletteOpen: false,
  }),
  actions: {
    toggleTheme() {
      this.theme = this.theme === "dark" ? "light" : "dark"
      document.documentElement.dataset.theme = this.theme === "dark" ? "dark" : ""
      localStorage.setItem("tf-theme", this.theme)
    },
    toggleDir() {
      this.dir = this.dir === "rtl" ? "ltr" : "rtl"
      document.documentElement.dir = this.dir
      document.documentElement.lang = this.dir === "rtl" ? "fa" : "en"
      localStorage.setItem("tf-dir", this.dir)
    },
    openPalette() {
      this.paletteOpen = true
    },
    closePalette() {
      this.paletteOpen = false
    },
  },
})