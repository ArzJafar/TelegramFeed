import { chromium } from "playwright-core"
import fs from "node:fs"
import path from "node:path"
import { fileURLToPath } from "node:url"

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const EXE = "/home/jafar/.cache/ms-playwright/chromium-1148/chrome-linux/chrome"
const BASE = process.env.TF_BASE ?? "http://127.0.0.1:5173"
const USER = process.env.TF_USERNAME ?? "jafar"
const PASSWORD = process.env.TF_PASSWORD
if (!PASSWORD) throw new Error("Set TF_PASSWORD")

const OUT = path.resolve(__dirname, "../../design/before")
fs.mkdirSync(OUT, { recursive: true })

const viewports = [
  { key: "390", width: 390, height: 844 },
  { key: "768", width: 768, height: 1024 },
  { key: "1440", width: 1440, height: 900 },
]
const themes = ["light", "dark"]
const langs = [
  { key: "fa", dir: "rtl", locale: "fa-IR" },
  { key: "en", dir: "ltr", locale: "en-US" },
]
const pages = [
  { key: "feed", path: "/", auth: true, ready: ".feed-list, .empty, .skeleton" },
  { key: "channels", path: "/channels", auth: true, ready: ".grid, main" },
  { key: "categories", path: "/categories", auth: true, ready: "main" },
  { key: "sync", path: "/sync", auth: true, ready: "main" },
  { key: "settings", path: "/settings", auth: true, ready: "main" },
  { key: "telegram-setup", path: "/telegram-setup", auth: true, ready: "main" },
  { key: "login", path: "/login", auth: false, ready: ".guest form" },
  { key: "setup", path: "/setup", auth: false, ready: ".guest form" },
]

const browser = await chromium.launch({ executablePath: EXE, args: ["--no-sandbox"] })
const report = []

async function makeContext({ width, height, locale, theme, dir, auth }) {
  const context = await browser.newContext({ viewport: { width, height }, locale })
  await context.addInitScript(({ theme, dir, lang }) => {
    localStorage.setItem("tf-theme", theme)
    localStorage.setItem("tf-dir", dir)
    document.documentElement.dataset.theme = theme === "dark" ? "dark" : ""
    document.documentElement.dir = dir
    document.documentElement.lang = lang
  }, { theme, dir, lang: locale.startsWith("fa") ? "fa" : "en" })
  if (auth) {
    const login = await context.request.post(`${BASE}/api/v1/auth/login`, {
      data: { username: USER, password: PASSWORD },
    })
    if (!login.ok()) throw new Error(`login failed: ${login.status()}`)
    await context.addCookies(await context.cookies())
  }
  return context
}

async function capture(page, file) {
  await page.screenshot({ path: file, fullPage: false, animations: "disabled" })
}

for (const vp of viewports) {
  for (const theme of themes) {
    for (const lang of langs) {
      const context = await makeContext({
        width: vp.width,
        height: vp.height,
        locale: lang.locale,
        theme,
        dir: lang.dir,
        auth: true,
      })
      const page = await context.newPage()
      const consoleErrors = []
      const pageErrors = []
      page.on("console", (m) => { if (m.type() === "error") consoleErrors.push(m.text()) })
      page.on("pageerror", (e) => pageErrors.push(String(e)))

      for (const spec of pages) {
        if (spec.auth) {
          const resp = await page.goto(BASE + spec.path, { waitUntil: "domcontentloaded", timeout: 30000 })
          await page.waitForSelector(spec.ready, { timeout: 15000 }).catch(() => {})
          await page.waitForTimeout(1200)
          const file = path.join(OUT, `${spec.key}__${lang.key}-${lang.dir}__${theme}__${vp.key}.png`)
          await capture(page, file)
          const meta = await page.evaluate(() => ({
            url: location.pathname + location.search,
            lang: document.documentElement.lang,
            dir: document.documentElement.dir,
            theme: document.documentElement.dataset.theme || "light",
            hscroll: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
            title: document.title,
            text: document.body.innerText.slice(0, 180).replace(/\s+/g, " "),
          }))
          report.push({ file: path.relative(OUT, file), viewport: vp.key, theme, lang: lang.key, screen: spec.key, http: resp?.status(), ...meta })
        }
      }
      await context.close()

      // Guest screens do not require a session.
      const guestContext = await makeContext({
        width: vp.width,
        height: vp.height,
        locale: lang.locale,
        theme,
        dir: lang.dir,
        auth: false,
      })
      const guestPage = await guestContext.newPage()
      for (const spec of pages.filter((p) => !p.auth)) {
        const resp = await guestPage.goto(BASE + spec.path, { waitUntil: "domcontentloaded", timeout: 30000 })
        await guestPage.waitForSelector(spec.ready, { timeout: 15000 }).catch(() => {})
        await guestPage.waitForTimeout(700)
        const file = path.join(OUT, `${spec.key}__${lang.key}-${lang.dir}__${theme}__${vp.key}.png`)
        await capture(guestPage, file)
        const meta = await guestPage.evaluate(() => ({
          url: location.pathname + location.search,
          lang: document.documentElement.lang,
          dir: document.documentElement.dir,
          theme: document.documentElement.dataset.theme || "light",
          hscroll: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
          title: document.title,
          text: document.body.innerText.slice(0, 180).replace(/\s+/g, " "),
        }))
        report.push({ file: path.relative(OUT, file), viewport: vp.key, theme, lang: lang.key, screen: spec.key, http: resp?.status(), ...meta })
      }
      await guestContext.close()
      if (consoleErrors.length || pageErrors.length) {
        console.error("PAGE ERRORS", { vp: vp.key, theme, lang: lang.key, consoleErrors: consoleErrors.slice(0, 5), pageErrors: pageErrors.slice(0, 5) })
      }
      console.log("done", vp.key, theme, lang.key)
    }
  }
}

// State captures: search palette, filters, empty states and lightbox.
fs.mkdirSync(path.join(OUT, "states"), { recursive: true })
const stateCases = [
  { key: "unread", url: "/?filter=unread", theme: "light", lang: "fa", vp: viewports[2] },
  { key: "saved-empty", url: "/?filter=bm", theme: "light", lang: "fa", vp: viewports[2] },
  { key: "channel-linuxor", url: "/?channel=1", theme: "dark", lang: "fa", vp: viewports[2] },
  { key: "channel-linuxor-en", url: "/?channel=1", theme: "light", lang: "en", vp: viewports[0] },
]
for (const c of stateCases) {
  const lang = langs.find((l) => l.key === c.lang)
  const context = await makeContext({ width: c.vp.width, height: c.vp.height, locale: lang.locale, theme: c.theme, dir: lang.dir, auth: true })
  const page = await context.newPage()
  await page.goto(BASE + c.url, { waitUntil: "domcontentloaded" })
  await page.waitForSelector(".feed-list, .empty, .skeleton", { timeout: 15000 }).catch(() => {})
  await page.waitForTimeout(1000)
  await capture(page, path.join(OUT, "states", `${c.key}__${c.lang}__${c.theme}__${c.vp.key}.png`))
  await context.close()
}

for (const theme of ["light", "dark"]) {
  for (const lang of langs) {
    const context = await makeContext({ width: 1440, height: 900, locale: lang.locale, theme, dir: lang.dir, auth: true })
    const page = await context.newPage()
    await page.goto(BASE + "/", { waitUntil: "domcontentloaded" })
    await page.waitForSelector("[data-feed-card]", { timeout: 15000 })
    await page.waitForTimeout(800)
    await page.keyboard.press("Control+K")
    await page.waitForTimeout(700)
    await capture(page, path.join(OUT, "states", `palette-empty__${lang.key}__${theme}__1440.png`))
    await page.keyboard.type("لینوکس")
    await page.waitForTimeout(1400)
    await capture(page, path.join(OUT, "states", `palette-results__${lang.key}__${theme}__1440.png`))
    await context.close()
  }
}

// Lightbox state from a real feed image.
{
  const context = await makeContext({ width: 1440, height: 900, locale: "fa-IR", theme: "light", dir: "rtl", auth: true })
  const page = await context.newPage()
  await page.goto(BASE + "/?channel=1", { waitUntil: "domcontentloaded" })
  await page.waitForSelector("[data-feed-card]", { timeout: 15000 })
  await page.waitForTimeout(1200)
  const imgButton = page.locator("[data-feed-card] button:has(img)").first()
  if (await imgButton.count()) {
    await imgButton.scrollIntoViewIfNeeded()
    await imgButton.click()
    await page.waitForTimeout(700)
    await capture(page, path.join(OUT, "states", "lightbox__fa__light__1440.png"))
  }
  await context.close()
}

fs.writeFileSync(path.join(OUT, "report.json"), JSON.stringify({
  capturedAt: new Date().toISOString(),
  base: BASE,
  total: report.length,
  hscrollFailures: report.filter((r) => r.hscroll).map((r) => r.file),
  screens: report,
}, null, 2))
await browser.close()
console.log(JSON.stringify({ total: report.length, hscrollFailures: report.filter((r) => r.hscroll).map((r) => r.file) }, null, 2))
