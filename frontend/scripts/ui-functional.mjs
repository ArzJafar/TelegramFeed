import { chromium } from "playwright-core"
import path from "node:path"

const EXE = "/home/jafar/.cache/ms-playwright/chromium-1148/chrome-linux/chrome"
const BASE = "http://localhost:5173"
const OUT = path.resolve("shots")
const USER = process.env.TF_USERNAME ?? "jafar"
const PASSWORD = process.env.TF_PASSWORD
if (!PASSWORD) throw new Error("Set TF_PASSWORD (and optionally TF_USERNAME) before running the functional check")
const browser = await chromium.launch({ executablePath: EXE, args: ["--no-sandbox"] })
const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: "fa-IR" })
await context.addInitScript(() => {
  localStorage.setItem("tf-theme", "light")
  localStorage.setItem("tf-dir", "rtl")
})
const login = await context.request.post(`${BASE}/api/v1/auth/login`, {
  data: { username: USER, password: PASSWORD },
})
if (!login.ok()) throw new Error(`login failed: ${login.status()}`)
await context.addCookies(await context.cookies())

const page = await context.newPage()
const errors = []
page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()) })
page.on("pageerror", (e) => errors.push(String(e)))

await page.goto(`${BASE}/`, { waitUntil: "domcontentloaded" })
await page.waitForSelector("[data-feed-card]", { timeout: 20000 })
await page.waitForTimeout(1200)

const initial = await page.evaluate(() => ({
  cards: document.querySelectorAll("[data-feed-card]").length,
  digest: document.querySelector(".panel .big")?.textContent ?? null,
  seg: Array.from(document.querySelectorAll(".seg button")).map((b) => ({ text: b.textContent?.trim(), on: b.classList.contains("on") })),
}))

await page.locator(".panel .go").click()
await page.waitForTimeout(4000)
const duringCatch = await page.evaluate(() => ({
  activeCard: Boolean(document.activeElement?.hasAttribute("data-feed-card")),
  activeKey: document.activeElement?.dataset.feedKey ?? null,
  cards: document.querySelectorAll("[data-feed-card]").length,
  seg: Array.from(document.querySelectorAll(".seg button")).map((b) => ({ text: b.textContent?.trim(), on: b.classList.contains("on") })),
}))
await page.waitForFunction(() => Boolean(document.activeElement?.hasAttribute("data-feed-card")), null, { timeout: 10000 })
await page.waitForTimeout(700)

const afterCatch = await page.evaluate(() => {
  const focused = document.activeElement
  const first = document.querySelector(".feed-list [data-feed-card]")
  return {
    focusedCard: Boolean(focused?.hasAttribute("data-feed-card")),
    focusedKey: focused?.dataset.feedKey ?? null,
    firstKey: first?.dataset.feedKey ?? null,
    focusedIsFirst: focused === first,
    seg: Array.from(document.querySelectorAll(".seg button")).map((b) => ({ text: b.textContent?.trim(), on: b.classList.contains("on") })),
    cards: document.querySelectorAll("[data-feed-card]").length,
    unread: document.querySelector(".panel .big")?.textContent ?? null,
  }
})
await page.screenshot({ path: path.join(OUT, "functional-catchup.png") })

await page.locator(".seg button", { hasText: /^همه$/ }).click()
await page.waitForTimeout(1600)
const afterAll = await page.evaluate(() => ({
  seg: Array.from(document.querySelectorAll(".seg button")).map((b) => ({ text: b.textContent?.trim(), on: b.classList.contains("on") })),
  cards: document.querySelectorAll("[data-feed-card]").length,
  focused: Boolean(document.activeElement?.hasAttribute("data-feed-card")),
}))

await page.keyboard.press("Control+K")
await page.waitForTimeout(400)
const paletteOpen = await page.evaluate(() => ({
  open: Boolean(document.querySelector("dialog.pal[open]")),
  focus: document.activeElement === document.querySelector("dialog.pal input"),
  results: document.querySelectorAll("dialog.pal li").length,
}))
await page.locator("dialog.pal li").first().click()
await page.waitForTimeout(2200)
const afterPalette = await page.evaluate(() => ({
  url: location.href,
  hasChannel: new URL(location.href).searchParams.has("channel"),
  cards: document.querySelectorAll("[data-feed-card]").length,
  palOpen: Boolean(document.querySelector("dialog.pal[open]")),
}))

const checks = {
  initialCards: initial.cards > 0,
  catchUpFocusedFirst: duringCatch.activeCard && afterCatch.focusedCard && afterCatch.focusedIsFirst,
  catchUpUnreadSeg: afterCatch.seg.some((b) => b.text === "خوانده‌نشده" && b.on),
  resetSeg: afterAll.seg.some((b) => b.text === "همه" && b.on),
  paletteOpened: paletteOpen.open && paletteOpen.focus && paletteOpen.results > 0,
  paletteChannelNav: afterPalette.hasChannel && afterPalette.cards > 0 && !afterPalette.palOpen,
  noErrors: errors.length === 0,
}

console.log(JSON.stringify({ initial, duringCatch, afterCatch, afterAll, paletteOpen, afterPalette, errors, checks, ok: Object.values(checks).every(Boolean) }, null, 2))
await browser.close()
if (!Object.values(checks).every(Boolean)) process.exitCode = 1