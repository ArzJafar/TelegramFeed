/* Direction C — «تختهٔ کانال‌ها» interactions (vanilla JS, no dependencies) */
(() => {
  "use strict";

  const { posts: seed, channels, categories, channelById, categoryById } = window.TF;
  const posts = seed.map((p) => ({ ...p, unread: Boolean(p.unread), bookmarked: Boolean(p.bookmarked) }));
  const byKey = new Map(posts.map((p) => [p.key, p]));
  const params = new URLSearchParams(location.search);
  const state = {
    view: "all",
    category: "all",
    activeChannel: channels[0].id,
    current: null,
    selected: null,
  };

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const fa = (n) => new Intl.NumberFormat("fa-IR").format(n);
  const esc = (value) =>
    String(value ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
  const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

  const ICON = {
    bookmark: '<svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true"><path d="M6.5 4.5h11v16l-5.5-3.8-5.5 3.8z"/></svg>',
    external: '<svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true"><path d="M14 5h5v5M19 5l-8 8M11 6H6.5A1.5 1.5 0 0 0 5 7.5v10A1.5 1.5 0 0 0 6.5 19h10a1.5 1.5 0 0 0 1.5-1.5V14"/></svg>',
    inbox: '<svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true"><path d="M4 13.5 6.5 6h11L20 13.5V18H4z"/><path d="M4 13.5h4.5l1.2 2h4.6l1.2-2H20"/></svg>',
  };
  const VIEW_HEADING = { all: "تختهٔ کانال‌ها", unread: "تازه‌ها", bm: "نشان‌شده‌ها" };
  const CATEGORIES = [{ id: "all", name: "همه" }].concat(categories);

  const unreadCount = () => posts.filter((p) => p.unread).length;
  const bookmarkCount = () => posts.filter((p) => p.bookmarked).length;
  const when = (post) => `${post.day === "today" ? "امروز" : "دیروز"}، ${post.time}`;

  function visibleChannels() {
    if (state.category === "all") return channels;
    return channels.filter((c) => c.categoryId === Number(state.category));
  }
  function channelPosts(ch) {
    let list = posts.filter((p) => p.channelId === ch.id);
    if (state.view === "unread") list = list.filter((p) => p.unread);
    if (state.view === "bm") list = list.filter((p) => p.bookmarked);
    return list;
  }
  function totalShown() {
    return visibleChannels().reduce((sum, ch) => sum + channelPosts(ch).length, 0);
  }

  function bodyHtml(post) {
    return post.body
      .filter((block, i) => !(i === 0 && block.type === "p" && block.text.trim() === post.title.trim()))
      .map((block) => {
        if (block.type === "list") return `<ul>${block.items.map((item) => `<li>${esc(item)}</li>`).join("")}</ul>`;
        if (block.type === "quote") return `<blockquote>${esc(block.text)}</blockquote>`;
        return `<p>${esc(block.text)}</p>`;
      })
      .join("");
  }
  function readerMediaHtml(post) {
    if (!post.media.length) return "";
    if (post.media.length === 1) {
      const m = post.media[0];
      const tall = m.h / m.w > 1.05;
      return `<figure class="ra-figure${tall ? " is-tall" : ""}">
        <img src="${esc(m.src)}" alt="${esc(m.alt)}" width="${m.w}" height="${m.h}" decoding="async">
      </figure>`;
    }
    return `<div class="ra-gallery">${post.media
      .map((m) => `<img src="${esc(m.src)}" alt="${esc(m.alt)}" width="${m.w}" height="${m.h}" loading="lazy" decoding="async">`)
      .join("")}</div>`;
  }

  /* ---------- Header, rail counts, category chips ---------- */
  function renderHeader() {
    const visible = visibleChannels();
    const total = totalShown();
    $("#view-heading").textContent = VIEW_HEADING[state.view];
    let sub = visible.length ? `${fa(visible.length)} کانال · ${fa(total)} پیام` : "بدون کانال در این دسته";
    if (state.category !== "all" && visible.length) sub += ` · دستهٔ ${categoryById[Number(state.category)].name}`;
    $("#view-sub").textContent = sub;

    $("#rail-count-all").textContent = fa(posts.length);
    $("#rail-count-unread").textContent = fa(unreadCount());
    $("#rail-count-bm").textContent = fa(bookmarkCount());
    $$(".rail [data-view]").forEach((btn) => {
      const active = btn.dataset.view === state.view;
      btn.classList.toggle("is-active", active);
      if (active) btn.setAttribute("aria-current", "page");
      else btn.removeAttribute("aria-current");
    });
    $("#mark-all").disabled = unreadCount() === 0;
  }

  function renderCategories() {
    $("#cat-chips").innerHTML = CATEGORIES.map((cat) => {
      const active = state.category === String(cat.id);
      return `<button type="button" class="${active ? "is-active" : ""}" data-cat="${cat.id}" aria-pressed="${active}">${esc(cat.name)}</button>`;
    }).join("");
    if (state.category === "all") {
      $("#cat-meta").textContent = "همهٔ دسته‌ها";
    } else {
      const cat = categoryById[Number(state.category)];
      $("#cat-meta").textContent = `${cat.name} · ${fa(totalShown())} پیام در این نما`;
    }
  }

  /* ---------- Mobile channel tabs ---------- */
  function renderTabs() {
    const visible = visibleChannels();
    if (visible.length && !visible.some((c) => c.id === state.activeChannel)) {
      state.activeChannel = visible[0].id;
    }
    $("#mobile-tabs").innerHTML = visible.map((ch) => {
      const unread = posts.filter((p) => p.channelId === ch.id && p.unread).length;
      const active = ch.id === state.activeChannel;
      return `<button type="button" class="mtab${active ? " is-active" : ""}" data-tab-channel="${ch.id}" aria-pressed="${active}">
        <img src="${esc(ch.avatar)}" alt="" width="22" height="22" loading="lazy">
        <span>${esc(ch.short)}</span>${unread ? `<span class="n">${fa(unread)}</span>` : ""}
      </button>`;
    }).join("");
  }

  /* ---------- Board ---------- */
  function cardHtml(post) {
    const thumb = post.media[0];
    const classes = ["post-card"];
    if (!post.unread) classes.push("is-read");
    if (state.current === post.key) classes.push("is-current");
    const bmLabel = post.bookmarked ? "برداشتن نشان" : "نشان کردن";
    return `<article class="${classes.join(" ")}" data-key="${post.key}">
      <div class="pc-top">
        <span class="pc-dot" aria-hidden="true"></span>
        <span class="pc-time">${esc(post.time)}</span>
        ${post.media.length > 1 ? `<span class="pc-media">${fa(post.media.length)} تصویر</span>` : ""}
        <button type="button" class="pc-bm-btn${post.bookmarked ? " is-on" : ""}" data-bm="${post.key}" aria-pressed="${post.bookmarked}" aria-label="${bmLabel}" title="${bmLabel}">${ICON.bookmark}</button>
      </div>
      <button type="button" class="pc-open" data-open="${post.key}" aria-label="${post.unread ? "خوانده‌نشده: " : ""}${esc(post.title)}">
        <span class="pc-title">${esc(post.title)}</span>
        <span class="pc-foot">
          ${thumb ? `<img class="pc-thumb" src="${esc(thumb.src)}" alt="${esc(thumb.alt)}" width="68" height="50" loading="lazy" decoding="async">` : ""}
          <span class="pc-dek">${esc(post.dek)}</span>
        </span>
      </button>
    </article>`;
  }

  function columnEmptyHtml(ch) {
    let title = "پیامی در این کانال نیست";
    let text = "پس از همگام‌سازی، پیام‌های این کانال اینجا می‌نشیند.";
    if (state.view === "unread") {
      title = "همهٔ پیام‌های این کانال خوانده شده است";
      text = "برای دیدن همهٔ پیام‌ها به نمای «تخته» برگردید.";
    } else if (state.view === "bm") {
      title = "نشانی در این کانال نیست";
      text = "برای نگه داشتن پیام‌ها، نشان روی کارت‌ها را فعال کنید.";
    }
    return `<div class="col-empty">${ICON.inbox}<b>${esc(title)}</b><p>${esc(text)}</p></div>`;
  }

  function boardEmptyHtml() {
    const catName = categoryById[Number(state.category)]?.name || "";
    return `<div class="board-empty">
      <b>در دستهٔ «${esc(catName)}» کانالی در این تخته نیست</b>
      <p>این دسته در دادهٔ این ماکت کانال همگام‌شده‌ای ندارد. فیلتر دسته را بردارید تا همهٔ کانال‌ها را ببینید.</p>
      <button type="button" class="btn btn-solid" data-action="reset-filters">نمایش همهٔ کانال‌ها</button>
    </div>`;
  }

  function columnHtml(ch) {
    const list = channelPosts(ch);
    const unread = posts.filter((p) => p.channelId === ch.id && p.unread).length;
    const cat = categoryById[ch.categoryId];
    const active = ch.id === state.activeChannel;
    const body = list.length ? list.map(cardHtml).join("") : columnEmptyHtml(ch);
    return `<section class="col${active ? " is-mobile-active" : ""}" data-col="${ch.id}" aria-labelledby="col-title-${ch.id}">
      <header class="col-head">
        <img src="${esc(ch.avatar)}" alt="" width="34" height="34" loading="lazy">
        <div class="col-title">
          <b id="col-title-${ch.id}" dir="auto">${esc(ch.title)}</b>
          <span class="col-sub">${esc(cat.name)} · <span class="handle" dir="ltr">@${esc(ch.username)}</span></span>
        </div>
        <span class="col-badge${unread ? " fresh" : ""}">${unread ? `${fa(unread)} تازه` : "خوانده"}</span>
      </header>
      <div class="col-scroll">${body}</div>
    </section>`;
  }

  function renderBoard(preserveScroll = true) {
    const board = $("#board");
    const scrolled = new Map();
    if (preserveScroll) {
      $$(".col", board).forEach((col) => {
        const sc = $(".col-scroll", col);
        if (sc) scrolled.set(col.dataset.col, sc.scrollTop);
      });
    }
    const visible = visibleChannels();
    if (visible.length && !visible.some((c) => c.id === state.activeChannel)) {
      state.activeChannel = visible[0].id;
    }
    board.classList.toggle("is-empty", visible.length === 0);
    if (!visible.length) {
      board.innerHTML = boardEmptyHtml();
      return;
    }
    board.innerHTML = visible.map(columnHtml).join("");
    if (preserveScroll) {
      $$(".col", board).forEach((col) => {
        const sc = $(".col-scroll", col);
        if (sc && scrolled.has(col.dataset.col)) sc.scrollTop = scrolled.get(col.dataset.col);
      });
    }
    if (state.current && !$(`.post-card[data-key="${state.current}"]`, board)) state.current = null;
  }

  function renderAll(preserveScroll = true) {
    const visible = visibleChannels();
    if (visible.length && !visible.some((c) => c.id === state.activeChannel)) {
      state.activeChannel = visible[0].id;
    }
    renderHeader();
    renderCategories();
    renderTabs();
    renderBoard(preserveScroll);
    syncThemeControls();
    if ($("#reader-dialog").open) renderReader(false);
  }

  /* ---------- Focused reader ---------- */
  const readerDialog = $("#reader-dialog");

  function renderReader(resetScroll = false) {
    const post = byKey.get(state.selected);
    if (!post) return;
    const ch = channelById[post.channelId];
    const cat = categoryById[ch.categoryId];

    const bm = $("#reader-bm");
    bm.setAttribute("aria-pressed", String(post.bookmarked));
    bm.setAttribute("aria-label", post.bookmarked ? "برداشتن نشان از پیام" : "نشان کردن پیام");
    bm.title = post.bookmarked ? "برداشتن نشان" : "نشان کردن";
    bm.querySelector(".label").textContent = post.bookmarked ? "نشان‌شده" : "نشان";

    const rd = $("#reader-read");
    rd.setAttribute("aria-pressed", String(!post.unread));
    rd.setAttribute("aria-label", post.unread ? "علامت‌گذاری به‌عنوان خوانده‌شده" : "علامت‌گذاری به‌عنوان خوانده‌نشده");
    rd.title = post.unread ? "خواندم" : "خوانده شد";
    rd.querySelector(".label").textContent = post.unread ? "خواندم" : "خوانده شد";

    const tg = $("#reader-tg");
    if (post.tg) {
      tg.href = post.tg;
      tg.hidden = false;
    } else {
      tg.removeAttribute("href");
      tg.hidden = true;
    }

    const countLabel = post.media.length > 1 ? `${fa(post.media.length)} تصویر` : post.media.length === 1 ? "یک تصویر" : "پیام متنی";
    const links = post.links.length
      ? `<div class="ra-links">
          <div class="ra-links-label">پیوندهای این پیام</div>
          ${post.links.map((l) => `<a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">${esc(l.label)}${ICON.external}</a>`).join("")}
        </div>`
      : "";

    $("#reader-article").innerHTML = `
      <header>
        <div class="ra-kicker">
          <img src="${esc(ch.avatar)}" alt="" width="24" height="24">
          <b dir="auto">${esc(ch.title)}</b><i aria-hidden="true">·</i><span>${esc(cat.name)}</span>
          <i aria-hidden="true">·</i><span>${when(post)}</span><i aria-hidden="true">·</i><span>${countLabel}</span>
        </div>
        <h2 class="ra-title" id="reader-title" tabindex="-1">${esc(post.title)}</h2>
        <p class="ra-dek">${esc(post.dek)}</p>
      </header>
      ${readerMediaHtml(post)}
      <div class="ra-body">${bodyHtml(post)}</div>
      ${links}
      <footer class="ra-foot">
        <span>منتشرشده در کانال ${esc(ch.title)}</span>
        ${post.tg ? `<a href="${esc(post.tg)}" target="_blank" rel="noopener noreferrer">مشاهده در تلگرام${ICON.external}</a>` : ""}
      </footer>`;
    if (resetScroll) $("#reader-scroll").scrollTop = 0;
  }

  function openReader(key) {
    if (!byKey.has(key)) return;
    state.selected = key;
    renderReader(true);
    if (!readerDialog.open) readerDialog.showModal();
    requestAnimationFrame(() => {
      $("#reader-title")?.focus({ preventScroll: true });
    });
  }

  /* ---------- Actions ---------- */
  function toggleBookmark(key, restoreFocus = false) {
    const post = byKey.get(key);
    if (!post) return;
    post.bookmarked = !post.bookmarked;
    if (state.view === "bm") state.current = null;
    renderAll(true);
    if (!readerDialog.open) {
      toast(post.bookmarked ? "به نشان‌شده‌ها افزوده شد" : "از نشان‌شده‌ها برداشته شد");
      if (restoreFocus) {
        requestAnimationFrame(() => {
          const btn = $(`.pc-bm-btn[data-bm="${key}"]`);
          btn?.focus({ preventScroll: true });
        });
      }
    }
  }
  function toggleRead(key, restoreFocus = false) {
    const post = byKey.get(key);
    if (!post) return;
    post.unread = !post.unread;
    renderAll(true);
    if (!readerDialog.open) {
      toast(post.unread ? "به خوانده‌نشده‌ها برگشت" : "خوانده‌شده علامت خورد");
      if (restoreFocus) {
        requestAnimationFrame(() => {
          const btn = $(`.pc-open[data-open="${key}"]`);
          btn?.focus({ preventScroll: true });
        });
      }
    }
  }
  function markAllRead() {
    const count = unreadCount();
    if (!count) {
      toast("خوانده‌نشده‌ای نیست");
      return;
    }
    posts.forEach((p) => { p.unread = false; });
    state.current = null;
    renderAll(true);
    toast(`${fa(count)} پیام خوانده‌شده علامت خورد`);
  }

  function setView(view) {
    if (!VIEW_HEADING[view]) return;
    state.view = view;
    state.current = null;
    renderAll(false);
  }
  function setCategory(cat) {
    if (cat !== "all" && !categoryById[Number(cat)]) return;
    state.category = cat;
    state.current = null;
    renderAll(false);
  }
  function resetFilters() {
    state.category = "all";
    state.view = "all";
    state.current = null;
    renderAll(false);
  }

  function moveCurrent(delta) {
    const cards = $$("#board .post-card").filter((el) => el.offsetParent !== null);
    if (!cards.length) return;
    const keys = cards.map((el) => el.dataset.key);
    let idx = keys.indexOf(state.current);
    if (idx === -1) idx = delta > 0 ? 0 : keys.length - 1;
    else idx = Math.min(keys.length - 1, Math.max(0, idx + delta));
    state.current = keys[idx];
    $$("#board .post-card").forEach((el) => el.classList.toggle("is-current", el.dataset.key === state.current));
    const el = $(`#board .post-card[data-key="${state.current}"]`);
    el?.scrollIntoView({ block: "nearest", behavior: reduced() ? "auto" : "smooth" });
  }

  /* ---------- Theme ---------- */
  function syncThemeControls() {
    const dark = document.documentElement.dataset.theme === "dark";
    $$("[data-theme-toggle]").forEach((el) => {
      const label = el.querySelector(".theme-label");
      if (label) label.textContent = dark ? "تم روشن" : "تم تاریک";
      else el.setAttribute("aria-label", dark ? "تغییر به تم روشن" : "تغییر به تم تاریک");
    });
  }
  function toggleTheme() {
    const next = document.documentElement.dataset.theme === "dark" ? "" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("tf-dir-c-theme", next === "dark" ? "dark" : "light"); } catch (e) {}
    syncThemeControls();
  }

  /* ---------- Toast ---------- */
  let toastTimer = null;
  function toast(message) {
    const el = $("#toast");
    el.textContent = message;
    el.classList.add("is-on");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("is-on"), 2600);
  }

  /* ---------- Search ---------- */
  const searchDialog = $("#search-dialog");
  const searchInput = $("#search-input");
  const searchResults = $("#search-results");
  let hits = [];
  let hitIndex = 0;

  function normalize(value) {
    return value
      .normalize("NFKD")
      .replace(/[\u064B-\u0652]/g, "")
      .replace(/[يى]/g, "ی")
      .replace(/ك/g, "ک")
      .replace(/\u200c/g, " ")
      .replace(/\s+/g, " ")
      .trim()
      .toLowerCase();
  }
  const haystack = new Map(
    posts.map((p) => [
      p.key,
      normalize(
        [p.title, p.dek, channelById[p.channelId].title, channelById[p.channelId].short]
          .concat(p.links.map((l) => l.label))
          .concat(p.body.map((b) => b.text || (b.items || []).join(" ")))
          .join(" "),
      ),
    ]),
  );

  function runSearch(raw) {
    const terms = normalize(raw).split(" ").filter(Boolean);
    if (!terms.length) {
      hits = posts.slice(0, 6);
      $("#search-label").textContent = "تازه‌ترین پیام‌ها";
    } else {
      hits = posts.filter((p) => terms.every((term) => haystack.get(p.key).includes(term))).slice(0, 8);
      $("#search-label").textContent = hits.length ? `${fa(hits.length)} نتیجه` : "نتیجه‌ای نیست";
    }
    hitIndex = 0;
    renderSearch(raw);
  }
  function renderSearch(raw = "") {
    if (!hits.length) {
      searchResults.innerHTML = `<li class="cmd-empty" role="presentation">برای «${esc(raw.trim())}» نتیجه‌ای پیدا نشد. عبارت کوتاه‌تری را امتحان کنید یا نام کانال را بنویسید.</li>`;
      searchInput.removeAttribute("aria-activedescendant");
      return;
    }
    searchResults.innerHTML = hits
      .map((p, i) => {
        const ch = channelById[p.channelId];
        return `<li class="cmd-item${i === hitIndex ? " is-sel" : ""}" id="search-opt-${i}" role="option" aria-selected="${i === hitIndex}" data-result="${p.key}">
          <b>${esc(p.title)}</b><small>${esc(ch.short)} · ${esc(p.time)}</small>
          <span>${esc(p.dek)}</span>
        </li>`;
      })
      .join("");
    searchInput.setAttribute("aria-activedescendant", `search-opt-${hitIndex}`);
  }
  function moveHit(delta) {
    if (!hits.length) return;
    hitIndex = (hitIndex + delta + hits.length) % hits.length;
    $$(".cmd-item", searchResults).forEach((el, i) => {
      const on = i === hitIndex;
      el.classList.toggle("is-sel", on);
      el.setAttribute("aria-selected", String(on));
      if (on) el.scrollIntoView({ block: "nearest" });
    });
    searchInput.setAttribute("aria-activedescendant", `search-opt-${hitIndex}`);
  }
  function openSearch() {
    if (!searchDialog.open) searchDialog.showModal();
    searchInput.value = "";
    runSearch("");
    requestAnimationFrame(() => searchInput.focus({ preventScroll: true }));
  }
  function closeSearch() {
    if (searchDialog.open) searchDialog.close();
  }
  function chooseHit(key) {
    if (!key || !byKey.has(key)) return;
    closeSearch();
    openReader(key);
  }

  /* ---------- Info dialog ---------- */
  const INFO = {
    channels: {
      title: "کانال‌ها در بازطراحی",
      text: "در این ماکت کانال‌ها ستون‌های تخته‌اند. صفحهٔ مدیریت کانال‌ها در پیاده‌سازی نهایی با همین زبان طراحی بازطراحی می‌شود و رفتارهای امروز کامل می‌مانند:",
      items: [
        "افزودن کانال عمومی با نام کاربری یا نشانی و انتخاب دسته",
        "ویرایش دسته و توضیح، فعال یا غیرفعال کردن و حذف کانال",
        "همگام‌سازی دستی و نمایش خطای همگام‌سازی هر کانال",
      ],
    },
    categories: {
      title: "دسته‌ها در بازطراحی",
      text: "در این ماکت دسته‌ها به‌جای صفحهٔ جدا، فیلتر بالای تخته شده‌اند تا کانال‌های هر دسته را کنار هم ببینید. در پیاده‌سازی نهایی این‌ها هم حفظ می‌شوند:",
      items: [
        "ساخت، ویرایش و حذف دسته‌ها",
        "گروه‌بندی کانال‌ها زیر هر دسته",
        "فیلتر کانال‌های تخته بر اساس دسته",
      ],
    },
    sync: {
      title: "همگام‌سازی در بازطراحی",
      text: "وضعیت همگام‌سازی در پیاده‌سازی نهایی با همین توکن‌ها و سلسله‌مراتب بازطراحی می‌شود و این بخش‌ها حفظ می‌شوند:",
      items: [
        "آخرین همگام‌سازی هر کانال و کارهای اخیر",
        "همگام‌سازی کامل و همگام‌سازی دستی هر کانال",
        "شمای کلی بازیابی رسانه و خطاهای همگام‌سازی",
      ],
    },
    settings: {
      title: "تنظیمات و راه‌اندازی تلگرام",
      text: "تنظیمات برنامه و اتصال اختیاری تلگرام برای کانال‌های خصوصی در پیاده‌سازی نهایی با همین زبان طراحی بازطراحی می‌شوند. در این ماکت، تم روشن و تاریک از نوار کنار و نوار بالای گوشی در دسترس است.",
      items: [
        "تنظیمات برنامه",
        "اتصال اختیاری تلگرام برای کانال‌های خصوصی",
      ],
    },
  };
  function openInfo(kind) {
    const info = INFO[kind] || INFO.channels;
    $("#info-title").textContent = info.title;
    $("#info-text").textContent = info.text;
    $("#info-list").innerHTML = info.items.map((item) => `<li>${esc(item)}</li>`).join("");
    $("#info-dialog").showModal();
  }

  /* ---------- Events ---------- */
  document.addEventListener("click", (event) => {
    const themeBtn = event.target.closest("[data-theme-toggle]");
    if (themeBtn) toggleTheme();
  });

  $(".rail").addEventListener("click", (event) => {
    const viewBtn = event.target.closest("[data-view]");
    if (viewBtn) { setView(viewBtn.dataset.view); return; }
    const infoBtn = event.target.closest("[data-info]");
    if (infoBtn) openInfo(infoBtn.dataset.info);
  });

  $("#cat-chips").addEventListener("click", (event) => {
    const btn = event.target.closest("[data-cat]");
    if (btn) setCategory(btn.dataset.cat);
  });

  $("#mobile-tabs").addEventListener("click", (event) => {
    const btn = event.target.closest("[data-tab-channel]");
    if (!btn) return;
    state.activeChannel = Number(btn.dataset.tabChannel);
    state.current = null;
    renderTabs();
    renderBoard(false);
  });

  $("#board").addEventListener("click", (event) => {
    const reset = event.target.closest('[data-action="reset-filters"]');
    if (reset) { resetFilters(); return; }
    const bm = event.target.closest("[data-bm]");
    if (bm) { toggleBookmark(bm.dataset.bm, true); return; }
    const open = event.target.closest("[data-open]");
    if (open) { openReader(open.dataset.open); return; }
    const card = event.target.closest(".post-card[data-key]");
    if (card) openReader(card.dataset.key);
  });

  $("#mark-all").addEventListener("click", markAllRead);
  $("#search-open").addEventListener("click", openSearch);

  $("#reader-close").addEventListener("click", () => readerDialog.close());
  $("#reader-bm").addEventListener("click", () => toggleBookmark(state.selected));
  $("#reader-read").addEventListener("click", () => toggleRead(state.selected));
  readerDialog.addEventListener("click", (event) => {
    if (event.target === readerDialog) readerDialog.close();
  });
  readerDialog.addEventListener("close", () => {
    renderAll(true);
  });

  /* Search events */
  searchInput.addEventListener("input", (event) => runSearch(event.target.value));
  searchDialog.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown") { event.preventDefault(); moveHit(1); }
    else if (event.key === "ArrowUp") { event.preventDefault(); moveHit(-1); }
    else if (event.key === "Enter") { event.preventDefault(); if (hits[hitIndex]) chooseHit(hits[hitIndex].key); }
  });
  searchResults.addEventListener("click", (event) => {
    const item = event.target.closest("[data-result]");
    if (item) chooseHit(item.dataset.result);
  });
  searchDialog.addEventListener("click", (event) => {
    if (event.target === searchDialog) closeSearch();
  });
  searchDialog.addEventListener("close", () => {
    hits = [];
    hitIndex = 0;
    searchInput.removeAttribute("aria-activedescendant");
  });

  /* Info events */
  $("#info-close").addEventListener("click", () => $("#info-dialog").close());
  $("#info-dialog").addEventListener("click", (event) => {
    if (event.target === $("#info-dialog")) $("#info-dialog").close();
  });

  /* Global shortcuts */
  document.addEventListener("keydown", (event) => {
    const target = event.target instanceof Element ? event.target : null;
    const typing = target && target.closest("input, textarea, select, [contenteditable='true']");
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      if (searchDialog.open) closeSearch();
      else openSearch();
      return;
    }
    if (event.key === "/" && !typing && !document.querySelector("dialog[open]")) {
      event.preventDefault();
      openSearch();
      return;
    }
    if (typing || event.ctrlKey || event.metaKey || event.altKey) return;
    if (document.querySelector("dialog[open]")) return;
    const key = event.key.length === 1 ? event.key.toLowerCase() : event.key;
    if (key === "j" || event.key === "ArrowDown") { event.preventDefault(); moveCurrent(1); }
    else if (key === "k" || event.key === "ArrowUp") { event.preventDefault(); moveCurrent(-1); }
    else if (event.key === "Enter" && state.current) { event.preventDefault(); openReader(state.current); }
    else if (key === "e" && state.current) { event.preventDefault(); toggleRead(state.current, true); }
    else if (key === "b" && state.current) { event.preventDefault(); toggleBookmark(state.current, true); }
    else if (key === "o" && state.current) {
      const post = byKey.get(state.current);
      if (post?.tg) window.open(post.tg, "_blank", "noopener,noreferrer");
    }
  });

  /* ---------- Init ---------- */
  renderAll(false);
  if (params.get("dialog") === "search") openSearch();
  if (params.get("post") && byKey.has(params.get("post"))) openReader(params.get("post"));
})();
