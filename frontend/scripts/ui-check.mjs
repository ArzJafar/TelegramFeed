import { chromium } from "playwright-core"
import fs from "node:fs"
import path from "node:path"

const EXE = "/home/jafar/.cache/ms-playwright/chromium-1148/chrome-linux/chrome"
const BASE = "http://localhost:5173"
const USER = process.env.TF_USERNAME ?? "jafar"
const PASSWORD = process.env.TF_PASSWORD
if (!PASSWORD) throw new Error("Set TF_PASSWORD (and optionally TF_USERNAME) before running the UI checks")
const OUT = path.resolve("shots")
fs.mkdirSync(OUT, { recursive: true })

const cases = [
  { name: "light-rtl-1440", width: 1440, height: 900, theme: "light", dir: "rtl", auth: true },
  { name: "dark-rtl-1440", width: 1440, height: 900, theme: "dark", dir: "rtl", auth: true },
  { name: "light-ltr-1440", width: 1440, height: 900, theme: "light", dir: "ltr", auth: true },
  { name: "dark-ltr-1100", width: 1100, height: 800, theme: "dark", dir: "ltr", auth: true },
  { name: "dark-rtl-390", width: 390, height: 844, theme: "dark", dir: "rtl", auth: true },
  { name: "guest-login-1440", width: 1440, height: 900, theme: "light", dir: "rtl", auth: false },
]

const browser = await chromium.launch({ executablePath: EXE, args: ["--no-sandbox"] })
const results = []

for (const c of cases) {
  const context = await browser.newContext({
    viewport: { width: c.width, height: c.height },
    locale: c.dir === "rtl" ? "fa-IR" : "en-US",
  })
  await context.addInitScript(({ theme, dir }) => {
    localStorage.setItem("tf-theme", theme)
    localStorage.setItem("tf-dir", dir)
  }, { theme: c.theme, dir: c.dir })

  if (c.auth) {
    const login = await context.request.post(`${BASE}/api/v1/auth/login`, {
      data: { username: USER, password: PASSWORD },
    })
    if (!login.ok()) throw new Error(`login failed: ${login.status()}`)
    await context.addCookies(await context.cookies())
  }

  const page = await context.newPage()
  const consoleErrors = []
  const pageErrors = []
  page.on("console", (m) => { if (m.type() === "error") consoleErrors.push(m.text()) })
  page.on("pageerror", (e) => pageErrors.push(String(e)))

  const resp = await page.goto(BASE + "/", { waitUntil: "domcontentloaded", timeout: 30000 })
  if (c.auth) await page.waitForSelector(".feed-list, .empty, .skeleton", { timeout: 20000 }).catch(() => {})
  else await page.waitForSelector(".guest", { timeout: 20000 }).catch(() => {})
  await page.waitForTimeout(2000)

  const state = await page.evaluate(() => {
    const q = (s) => document.querySelectorAll(s)
    const shell = q(".shell")[0]
    const rails = q(".rail")
    const svgs = Array.from(q("svg"))
    return {
      title: document.title,
      url: location.href,
      shellDisplay: shell ? getComputedStyle(shell).display : null,
      shellCols: shell ? getComputedStyle(shell).gridTemplateColumns : null,
      railCount: rails.length,
      railSticky: rails.length ? getComputedStyle(rails[0]).position : null,
      railTop: rails.length ? getComputedStyle(rails[0]).top : null,
      theme: document.documentElement.dataset.theme || "light",
      dir: document.documentElement.dir,
      lang: document.documentElement.lang,
      hscroll: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
      scrollWidth: document.documentElement.scrollWidth,
      clientWidth: document.documentElement.clientWidth,
      bigSvg: svgs.filter((s) => {
        const r = s.getBoundingClientRect()
        return r.width > 64 || r.height > 64
      }).map((s) => ({ w: Math.round(s.getBoundingClientRect().width), h: Math.round(s.getBoundingClientRect().height), parent: s.parentElement?.className?.slice(0, 60) })),
      postCount: q(".post").length,
      cardCount: q("[data-feed-card]").length,
      oldRail: q('nav.rail.bg-\\[var\\(--surface\\)\\]').length,
      segCount: q(".seg button").length,
      tabbarDisplay: q(".tabbar")[0] ? getComputedStyle(q(".tabbar")[0]).display : null,
      panelDisplay: q(".panel")[0] ? getComputedStyle(q(".panel")[0]).display : null,
      digestBig: q(".panel .big")[0]?.textContent ?? null,
      digestActs: q(".panel .act").length,
      guest: q(".guest")[0] ? getComputedStyle(q(".guest")[0]).display : null,
      loginForm: q(".guest form")[0] ? true : false,
      palOpen: q("dialog.pal[open]").length,
    }
  })

  const shot = path.join(OUT, c.name + ".png")
  await page.screenshot({ path: shot, fullPage: false })

  let palette = null
  if (c.auth) {
    await page.keyboard.press("Control+K")
    await page.waitForTimeout(400)
    palette = await page.evaluate(() => {
      const dialog = document.querySelector("dialog.pal")
      const input = dialog?.querySelector("input")
      return {
        open: Boolean(dialog?.open),
        focus: document.activeElement === input,
        placeholder: input?.getAttribute("placeholder") ?? null,
      }
    })
    if (palette?.open) {
      palette.initialResults = await page.locator("dialog.pal li").count()
      await page.keyboard.type("postgres")
      await page.waitForTimeout(900)
      palette.results = await page.locator("dialog.pal li").count()
      await page.keyboard.press("Escape")
      await page.waitForTimeout(300)
      palette.closed = !(await page.locator("dialog.pal[open]").count())
    }
  }

  results.push({ ...c, http: resp?.status(), ...state, consoleErrors, pageErrors, palette, shot })

  if (c.name === "light-rtl-1440") {
    const themeBtn = page.locator(".top .ib").last()
    const dirBtn = page.locator(".top .ib").first()
    try {
      await themeBtn.click()
    } catch (error) {
      const diag = await page.evaluate(() => ({
        url: location.href,
        shell: Boolean(document.querySelector(".shell")),
        top: Boolean(document.querySelector(".top")),
        ib: document.querySelectorAll(".top .ib").length,
        guest: Boolean(document.querySelector(".guest")),
        login: Boolean(document.querySelector(".guest form")),
        cards: document.querySelectorAll("[data-feed-card]").length,
        paletteOpen: Boolean(document.querySelector("dialog.pal[open]")),
      }))
      console.error("TOGGLE DIAG", JSON.stringify(diag))
      throw error
    }
    await page.waitForTimeout(300)
    const afterTheme = await page.evaluate(() => ({
      theme: document.documentElement.dataset.theme || "light",
      stored: localStorage.getItem("tf-theme"),
    }))
    await dirBtn.click()
    await page.waitForTimeout(300)
    const afterDir = await page.evaluate(() => ({
      dir: document.documentElement.dir,
      lang: document.documentElement.lang,
      stored: localStorage.getItem("tf-dir"),
    }))
    results.push({ name: "toggle-check", afterTheme, afterDir })
  }

  await context.close()
}

await browser.close()

console.log(JSON.stringify(results, null, 2))