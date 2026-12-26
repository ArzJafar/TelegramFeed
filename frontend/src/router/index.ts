import { createRouter, createWebHistory } from "vue-router"
import type { RouteRecordRaw } from "vue-router"
import { useAuthStore } from "@/stores/auth"

const routes: RouteRecordRaw[] = [
  { path: "/", name: "feed", component: () => import("@/pages/FeedView.vue"), meta: { requiresAuth: true, fullscreen: true } },
  { path: "/login", name: "login", component: () => import("@/pages/LoginView.vue"), meta: { guestOnly: true } },
  { path: "/setup", name: "setup", component: () => import("@/pages/SetupView.vue"), meta: { guestOnly: true } },
  { path: "/telegram-setup", name: "telegram-setup", component: () => import("@/pages/TelegramSetupView.vue"), meta: { requiresAuth: true } },
  { path: "/channels", name: "channels", component: () => import("@/pages/ChannelsView.vue"), meta: { requiresAuth: true } },
  { path: "/categories", name: "categories", component: () => import("@/pages/CategoriesView.vue"), meta: { requiresAuth: true } },
  { path: "/sync", name: "sync", component: () => import("@/pages/SyncView.vue"), meta: { requiresAuth: true } },
  { path: "/settings", name: "settings", component: () => import("@/pages/SettingsView.vue"), meta: { requiresAuth: true } },
  {
    path: "/sample",
    name: "sample",
    component: () => import("@/pages/SampleView.vue"),
    meta: { requiresAuth: true, bare: true },
  },
  { path: "/:pathMatch(.*)*", redirect: "/" },
]

export const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (!auth.initialized) {
    await auth.loadMe()
  }
  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    return { name: "login" }
  }
  if (to.meta.guestOnly && auth.isAuthenticated) {
    return { name: "feed" }
  }
  return true
})
