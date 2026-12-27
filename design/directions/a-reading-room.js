/* Direction A — «اتاق مطالعه» interactions (vanilla JS, no dependencies) */
(() => {
  "use strict";

  const { posts: seed, channels, categories, channelById, categoryById } = window.TF;
  const posts = seed.map((p) => ({ ...p, unread: Boolean(p.unread), bookmarked: Boolean(p.bookmarked) }));
  const byKey = new Map(posts.map((p) => [p.key, p]));
  const params = new URLSearchParams(location.search);
  const initialKey = byKey.has(params.get("post")) ? params.get("post") : "3:117250";
  const state = { view: "all", channel: null, category: null, selected: initialKey };

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const fa = (n) => new Intl.NumberFormat("fa-IR").format(n);
  const esc = (value) =>
    String(value ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
  const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const isPhone = () => matchMedia("(max-width: 700px)").matches;

  const ICON = {
    feed: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6.5h16M4 12h16M4 17.5h10"/></svg>',
    circle: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="7.5"/></svg>',
    bookmark: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.5 4.5h11v16l-5.5-3.8-5.5 3.8z"/></svg>',
    folder: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7.5h7l2 2h7v9.5H4z"/></svg>',
    external: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 5h5v5M19 5l-8 8M11 6H6.5A1.5 1.5 0 0 0 5 7.5v10A1.5 1.5 0 0 0 6.5 19h10a1.5 1.5 0 0 0 1.5-1.5V14"/></svg>',
    bookmarkFill: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.5 4.5h11v16l-5.5-3.8-5.5 3.8z"/></svg>',
    empty: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7.5h7l2 2h7v9.5H4z"/><path d="M9.5 13.5h5"/></svg>',
    search: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.6-3.6"/></svg>',
  };
  const DAY_LABEL = { today: "امروز · ۵ دی", yesterday: "دیروز · ۴ دی" };
  const VIEW_LABEL = { all: "خوراک", unread: "خوانده‌نشده‌ها", bookmarks: "نشان‌شده‌ها" };

  const unreadCount = () => posts.filter((p) => p.unread).length;
  const bookmarkCount = () => posts.filter((p) => p.bookmarked).length;

  function filtered() {
    let list = posts;
    if (state.category != null) list = list.filter((p) => channelById[p.channelId].categoryId === state.category);
    if (state.channel != null) list = list.filter((p) => p.channelId === state.channel);
    if (state.view === "unread") list = list.filter((p) => p.unread);
    if (state.view === "bookmarks") list = list.filter((p) => p.bookmarked);
    return list;
  }

  function heading() {
    if (state.channel != null) return channelById[state.channel].title;
    if (state.category != null) return categoryById[state.category].name;
    return VIEW_LABEL[state.view];
  }

  /* ---------- Render: sidebar ---------- */
  function renderSidebar() {
    const views = [
      { id: "all", label: "خوراک", count: posts.length, icon: ICON.feed },
      { id: "unread", label: "خوانده‌نشده‌ها", count: unreadCount(), icon: ICON.circle, fresh: true },
      { id: "bookmarks", label: "نشان‌شده‌ها", count: bookmarkCount(), icon: ICON.bookmark },
    ];
    $("#view-list").innerHTML = views
      .map((v) => {
        const active = state.view === v.id && state.channel == null && state.category == null;
        return `<button type="button" class="nav-row${active ? " is-active" : ""}" data-view="${v.id}"${active ? ' aria-current="true"' : ""}>
          ${v.icon}<span class="label">${esc(v.label)}</span>
          <span class="count${v.fresh && v.count ? " fresh" : ""}">${fa(v.count)}</span>
        </button>`;
      })
      .join("");

    $("#channel-list").innerHTML = channels
      .map((c) => {
        const count = posts.filter((p) => p.channelId === c.id && p.unread).length;
        const active = state.channel === c.id;
        return `<button type="button" class="nav-row channel${active ? " is-active" : ""}" data-channel="${c.id}"${active ? ' aria-current="true"' : ""} title="${esc(c.title)}">
          <img class="avatar-sm" src="${esc(c.avatar)}" alt="" width="26" height="26" loading="lazy">
          <span class="label" dir="auto">${esc(c.title)}</span>
          <span class="count${count ? " fresh" : ""}">${fa(count)}</span>
        </button>`;
      })
      .join("");

    $("#category-list").innerHTML = categories
      .map((cat) => {
        const count = posts.filter((p) => channelById[p.channelId].categoryId === cat.id && p.unread).length;
        const active = state.category === cat.id;
        return `<button type="button" class="nav-row cat${active ? " is-active" : ""}" data-category="${cat.id}"${active ? ' aria-current="true"' : ""}>
          ${ICON.folder}<span class="label">${esc(cat.name)}</span>
          <span class="count${count ? " fresh" : ""}">${fa(count)}</span>
        </button>`;
      })
      .join("");

    const unread = unreadCount();
    $("#today-summary").textContent = unread
      ? `${fa(unread)} پیام تازه از ${fa(posts.length)} پیام؛ حدود ${fa(Math.max(1, Math.round(unread * 0.7)))} دقیقه برای مرور.`
      : "همه‌چیز خوانده شده است.";
    $("#start-review").disabled = unread === 0;
    $("#mark-all").disabled = unread === 0;
  }

  /* ---------- Render: timeline ---------- */
  function emptyMarkup() {
    let title = "پیامی در این نما نیست";
    let text = "فیلتر فعلی نتیجه‌ای ندارد.";
    if (state.view === "bookmarks") {
      title = "هنوز پیامی نشان نشده است";
      text = "با دکمهٔ نشان در خواننده یا فهرست، پیام‌ها را برای بعد نگه دارید.";
    } else if (state.view === "unread") {
      title = "همه‌چیز خوانده شده است";
      text = "پیام تازهٔ دیگری در این نما نیست.";
    } else if (state.category != null) {
      title = `در دستهٔ «${categoryById[state.category].name}» پیامی نیست`;
      text = "کانال‌های این دسته هنوز پیامی همگام نکرده‌اند یا عضوی از آن‌ها در این نما نیست.";
    } else if (state.channel != null) {
      title = "در این کانال پیامی نیست";
      text = "هنوز پیامی از این کانال همگام نشده است.";
    }
    return `<div class="empty">
      <div class="empty-mark">${ICON.empty}</div>
      <h2>${esc(title)}</h2>
      <p>${esc(text)}</p>
      <button type="button" class="empty-btn" data-action="reset-filters">نمایش همهٔ پیام‌ها</button>
    </div>`;
  }

  function renderTimeline() {
    const list = filtered();
    const title = heading();
    const titleEl = $("#view-title");
    titleEl.textContent = title;
    titleEl.title = title;
    $("#view-count").textContent = list.length ? `${fa(list.length)} پیام` : "بدون پیام";

    const container = $("#timeline-list");
    if (!list.length) {
      container.innerHTML = emptyMarkup();
      $("#tl-end").textContent = "";
      return;
    }

    let html = "";
    let lastDay = null;
    for (const post of list) {
      if (post.day !== lastDay) {
        html += `<div class="day-label" role="presentation">${DAY_LABEL[post.day]}</div>`;
        lastDay = post.day;
      }
      const ch = channelById[post.channelId];
      const thumb = post.media[0];
      const classes = ["tl-item"];
      if (!post.unread) classes.push("is-read");
      if (state.selected === post.key) classes.push("is-selected");
      const label = `${post.unread ? "خوانده‌نشده: " : ""}${post.title} — ${ch.title}`;
      html += `<article class="${classes.join(" ")}" data-key="${post.key}" tabindex="0" role="button" aria-label="${esc(label)}">
        <div class="ti-meta">
          <span class="ti-dot" aria-hidden="true"></span>
          <img class="ti-av" src="${esc(ch.avatar)}" alt="" width="20" height="20" loading="lazy">
          <span class="ti-channel" dir="auto">${esc(ch.title)}</span>
          <span class="ti-time">${esc(post.time)}</span>
          ${post.media.length > 1 ? `<span class="ti-gallery">${fa(post.media.length)} تصویر</span>` : ""}
          ${post.bookmarked ? `<span class="ti-bm" aria-label="نشان‌شده">${ICON.bookmarkFill}</span>` : ""}
        </div>
        <div class="ti-body${thumb ? "" : " no-thumb"}">
          <div class="ti-text">
            <span class="ti-title">${esc(post.title)}</span>
            <p class="ti-excerpt">${esc(post.dek)}</p>
          </div>
          ${thumb ? `<img class="ti-thumb" src="${esc(thumb.src)}" alt="${esc(thumb.alt)}" width="72" height="54" loading="lazy" decoding="async">` : ""}
        </div>
      </article>`;
    }
    container.innerHTML = html;
    $("#tl-end").textContent = `پایان فهرست · ${fa(list.length)} پیام`;
  }

  function renderChrome() {
    $$(".chips [data-view]").forEach((btn) => {
      const active = state.view === btn.dataset.view && state.channel == null && state.category == null;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
    $$(".tabbar [data-tab]").forEach((btn) => {
      const tab = btn.dataset.tab;
      const active =
        (tab === "feed" && state.view === "all" && state.channel == null && state.category == null && !$("#search-dialog").open) ||
        (tab === "bookmarks" && state.view === "bookmarks" && state.channel == null && state.category == null) ||
        (tab === "channels" && document.body.classList.contains("sidebar-open"));
      btn.classList.toggle("is-active", active);
      if (active) btn.setAttribute("aria-current", "page");
      else btn.removeAttribute("aria-current");
    });
  }

  /* ---------- Render: reader ---------- */
  function articleBody(post) {
    return post.body
      .filter((block, i) => !(i === 0 && block.type === "p" && block.text.trim() === post.title.trim()))
      .map((block) => {
        if (block.type === "list") return `<ul>${block.items.map((item) => `<li>${esc(item)}</li>`).join("")}</ul>`;
        if (block.type === "quote") return `<blockquote>${esc(block.text)}</blockquote>`;
        return `<p>${esc(block.text)}</p>`;
      })
      .join("");
  }

  function articleMedia(post) {
    if (!post.media.length) return "";
    if (post.media.length === 1) {
      const m = post.media[0];
      const tall = m.h / m.w > 1.05;
      return `<figure class="art-figure${tall ? " is-tall" : ""}"><img src="${esc(m.src)}" alt="${esc(m.alt)}" width="${m.w}" height="${m.h}" decoding="async"></figure>`;
    }
    return `<div class="art-figure art-gallery">${post.media
      .map((m) => `<img src="${esc(m.src)}" alt="${esc(m.alt)}" width="${m.w}" height="${m.h}" loading="lazy" decoding="async">`)
      .join("")}</div>`;
  }

  function renderReader(resetScroll = false) {
    const post = byKey.get(state.selected) || posts[0];
    const ch = channelById[post.channelId];
    const cat = categoryById[ch.categoryId];

    $("#reader-source").innerHTML = `<img src="${esc(ch.avatar)}" alt="" width="22" height="22">
      <b dir="auto">${esc(ch.title)}</b><span class="keep" aria-hidden="true">·</span><span class="keep">${esc(cat.name)}</span>`;

    const bm = $("#reader-bookmark");
    bm.classList.add("is-on");
    bm.setAttribute("aria-pressed", String(post.bookmarked));
    bm.setAttribute("aria-label", post.bookmarked ? "برداشتن نشان از پیام" : "نشان کردن پیام");
    bm.title = post.bookmarked ? "برداشتن نشان" : "نشان کردن";
    bm.querySelector(".label").textContent = post.bookmarked ? "نشان‌شده" : "نشان";

    const rd = $("#reader-read");
    rd.classList.add("is-on");
    rd.setAttribute("aria-pressed", String(!post.unread));
    rd.setAttribute("aria-label", post.unread ? "علامت‌گذاری به‌عنوان خوانده‌شده" : "علامت‌گذاری به‌عنوان خوانده‌نشده");
    rd.title = post.unread ? "خواندم" : "خوانده شد";
    rd.querySelector(".label").textContent = post.unread ? "خواندم" : "خوانده شد";

    const tg = $("#reader-open-tg");
    if (post.tg) {
      tg.href = post.tg;
      tg.hidden = false;
    } else {
      tg.removeAttribute("href");
      tg.hidden = true;
    }

    const countLabel = post.media.length > 1 ? `${fa(post.media.length)} تصویر` : post.media.length === 1 ? "یک تصویر" : "پیام متنی";
    const links = post.links.length
      ? `<div class="art-links">
          <div class="art-links-label">پیوندهای این پیام</div>
          ${post.links
            .map((l) => `<a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">${esc(l.label)}${ICON.external}</a>`)
            .join("")}
        </div>`
      : "";

    $("#article").innerHTML = `
      <header class="art-head">
        <div class="art-kicker">
          <img src="${esc(ch.avatar)}" alt="" width="24" height="24">
          <b dir="auto">${esc(ch.title)}</b><i aria-hidden="true">•</i><span>${esc(cat.name)}</span>
        </div>
        <h2 class="art-title" id="art-title" tabindex="-1">${esc(post.title)}</h2>
        <p class="art-dek">${esc(post.dek)}</p>
        <div class="art-meta">
          <span>${post.day === "today" ? "امروز" : "دیروز"}، ${esc(post.time)}</span>
          <span class="sep" aria-hidden="true">·</span>
          <span>${countLabel}</span>
        </div>
      </header>
      ${articleMedia(post)}
      <div class="art-body">${articleBody(post)}</div>
      ${links}
      <footer class="art-foot">
        <span>منتشرشده در کانال ${esc(ch.title)}</span>
        ${post.tg ? `<a href="${esc(post.tg)}" target="_blank" rel="noopener noreferrer">مشاهده در تلگرام${ICON.external}</a>` : ""}
      </footer>`;

    if (resetScroll) $("#reader-scroll").scrollTop = 0;
  }

  function syncSelection() {
    const list = filtered();
    if (list.length && !list.some((p) => p.key === state.selected)) state.selected = list[0].key;
  }

  function renderAll(resetScroll = false) {
    syncSelection();
    renderSidebar();
    renderTimeline();
    renderReader(resetScroll);
    renderChrome();
    syncThemeControls();
  }

  function focusSoon(selector) {
    requestAnimationFrame(() => {
      const el = typeof selector === "string" ? $(selector) : selector;
      el?.focus({ preventScroll: true });
    });
  }

  /* ---------- Selection & filters ---------- */
  function selectPost(key, { focusTitle = true } = {}) {
    const post = byKey.get(key);
    if (!post) return;
    state.selected = key;
    renderTimeline();
    renderReader(true);
    if (isPhone()) document.body.classList.add("reader-open");
    closeDrawer(false);
    if (focusTitle) focusSoon("#art-title");
  }

  function closeReader() {
    document.body.classList.remove("reader-open");
    const selectedKey = state.selected;
    requestAnimationFrame(() => {
      const item = $(`.tl-item[data-key="${selectedKey}"]`);
      if (item) {
        item.focus({ preventScroll: true });
        item.scrollIntoView({ block: "nearest", behavior: reduced() ? "auto" : "smooth" });
      }
    });
  }

  function resetFeed() {
    state.view = "all";
    state.channel = null;
    state.category = null;
    renderAll();
    $("#timeline-scroll").scrollTop = 0;
  }

  function setView(view, focusSidebarRow = false) {
    if (!VIEW_LABEL[view]) return;
    state.view = view;
    state.channel = null;
    state.category = null;
    renderAll();
    $("#timeline-scroll").scrollTop = 0;
    closeDrawer(false);
    if (focusSidebarRow) focusSoon(`#view-list [data-view="${view}"]`);
  }

  function setChannel(id, focusSidebarRow = false) {
    if (!channelById[id]) return;
    state.channel = id;
    state.category = null;
    state.view = "all";
    renderAll();
    $("#timeline-scroll").scrollTop = 0;
    closeDrawer(false);
    if (focusSidebarRow) focusSoon(`#channel-list [data-channel="${id}"]`);
  }

  function setCategory(id, focusSidebarRow = false) {
    if (!categoryById[id]) return;
    state.category = id;
    state.channel = null;
    state.view = "all";
    renderAll();
    $("#timeline-scroll").scrollTop = 0;
    closeDrawer(false);
    if (focusSidebarRow) focusSoon(`#category-list [data-category="${id}"]`);
  }

  /* ---------- Post actions ---------- */
  function toggleBookmark(key) {
    const post = byKey.get(key);
    if (!post) return;
    post.bookmarked = !post.bookmarked;
    renderSidebar();
    renderTimeline();
    renderReader(false);
    renderChrome();
    toast(post.bookmarked ? "به نشان‌شده‌ها افزوده شد" : "از نشان‌شده‌ها برداشته شد");
  }

  function toggleRead(key) {
    const post = byKey.get(key);
    if (!post) return;
    post.unread = !post.unread;
    renderSidebar();
    renderTimeline();
    renderReader(false);
    renderChrome();
    toast(post.unread ? "به خوانده‌نشده‌ها برگشت" : "خوانده‌شده علامت خورد");
  }

  function markAllRead() {
    const count = unreadCount();
    if (!count) {
      toast("خوانده‌نشده‌ای نیست");
      return;
    }
    posts.forEach((p) => { p.unread = false; });
    renderAll(false);
    toast(`${fa(count)} پیام خوانده‌شده علامت خورد`);
  }

  function startReview() {
    const next = [...posts].reverse().find((p) => p.unread);
    if (!next) {
      toast("خوانده‌نشده‌ای نیست");
      return;
    }
    state.view = "all";
    state.channel = null;
    state.category = null;
    renderAll(false);
    selectPost(next.key);
    requestAnimationFrame(() => {
      const item = $(`.tl-item[data-key="${next.key}"]`);
      item?.scrollIntoView({ block: "center", behavior: reduced() ? "auto" : "smooth" });
    });
    toast("مرور از قدیمی‌ترین پیام خوانده‌نشده شروع شد");
  }

  /* ---------- Drawer, tabs, info ---------- */
  let drawerTrigger = null;
  function openDrawer(trigger) {
    drawerTrigger = trigger || document.activeElement;
    document.body.classList.add("sidebar-open");
    renderChrome();
    focusSoon("#close-drawer");
  }
  function closeDrawer(restoreFocus = true) {
    if (!document.body.classList.contains("sidebar-open")) return;
    document.body.classList.remove("sidebar-open");
    renderChrome();
    if (restoreFocus && drawerTrigger && document.contains(drawerTrigger)) {
      requestAnimationFrame(() => drawerTrigger.focus({ preventScroll: true }));
    }
  }

  const INFO = {
    channels: {
      title: "کانال‌ها در بازطراحی",
      text: "این ماکت فقط صفحهٔ خوراک و خواننده را زنده نشان می‌دهد. صفحهٔ کانال‌ها در پیاده‌سازی نهایی با همین زبان طراحی بازطراحی می‌شود و رفتارهای فعلی کامل می‌مانند: افزودن کانال عمومی با نام کاربری یا نشانی، انتخاب دسته و توضیح، همگام‌سازی دستی، فعال یا غیرفعال کردن و حذف کانال.",
    },
    categories: {
      title: "دسته‌ها در بازطراحی",
      text: "ساخت، ویرایش و حذف دسته‌ها و گروه‌بندی کانال‌ها در پیاده‌سازی نهایی حفظ می‌شود. این ماکت دسته‌ها را به‌جای صفحهٔ جدا، به‌عنوان فیلتر کنار کانال‌ها نشان می‌دهد.",
    },
    sync: {
      title: "همگام‌سازی در بازطراحی",
      text: "وضعیت آخرین همگام‌سازی هر کانال، کارهای اخیر، همگام‌سازی کامل و شمای کلی بازیابی رسانه در پیاده‌سازی نهایی با همین توکن‌ها و سلسله‌مراتب بازطراحی می‌شوند.",
    },
    settings: {
      title: "تنظیمات و راه‌اندازی تلگرام",
      text: "تنظیمات برنامه و اتصال اختیاری تلگرام برای کانال‌های خصوصی حفظ می‌شوند. در این ماکت، تم روشن و تاریک از همین صفحه و از نوار بالا در دسترس است.",
    },
    more: {
      title: "بخش‌های دیگر تلگرام‌فید",
      text: "این ماکتِ جهت الف فقط صفحهٔ خوراک و خواننده را زنده نشان می‌دهد. کانال‌ها، دسته‌ها، همگام‌سازی، تنظیمات و راه‌اندازی تلگرام در فهرست کامل فاز یک آمده‌اند و در پیاده‌سازی نهایی با همین زبان طراحی بازطراحی می‌شوند.",
    },
  };
  function openInfo(kind = "more") {
    const info = INFO[kind] || INFO.more;
    $("#info-title").textContent = info.title;
    $("#info-text").textContent = info.text;
    $("#info-dialog").showModal();
  }

  /* ---------- Search palette ---------- */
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
      searchResults.innerHTML = `<li class="pal-empty" role="presentation">برای «${esc(raw.trim())}» نتیجه‌ای پیدا نشد. عبارت کوتاه‌تری را امتحان کنید یا نام کانال را بنویسید.</li>`;
      searchInput.removeAttribute("aria-activedescendant");
      return;
    }
    searchResults.innerHTML = hits
      .map((p, i) => {
        const ch = channelById[p.channelId];
        return `<li class="pal-item${i === hitIndex ? " is-sel" : ""}" id="search-opt-${i}" role="option" aria-selected="${i === hitIndex}" data-result="${p.key}">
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
    $$(".pal-item", searchResults).forEach((el, i) => {
      const on = i === hitIndex;
      el.classList.toggle("is-sel", on);
      el.setAttribute("aria-selected", String(on));
      if (on) el.scrollIntoView({ block: "nearest" });
    });
    searchInput.setAttribute("aria-activedescendant", `search-opt-${hitIndex}`);
  }

  function openSearch() {
    closeDrawer(false);
    if (!searchDialog.open) searchDialog.showModal();
    searchInput.value = "";
    runSearch("");
    focusSoon(searchInput);
  }
  function closeSearch() {
    if (searchDialog.open) searchDialog.close();
  }
  function chooseHit(key) {
    if (!key || !byKey.has(key)) return;
    closeSearch();
    selectPost(key);
  }

  /* ---------- Theme, toast ---------- */
  function syncThemeControls() {
    const dark = document.documentElement.dataset.theme === "dark";
    $$(".theme-label").forEach((el) => { el.textContent = dark ? "تم روشن" : "تم تاریک"; });
    $$("[data-theme-toggle]").forEach((el) => {
      if (!el.classList.contains("theme-row")) {
        el.setAttribute("aria-label", dark ? "تغییر به تم روشن" : "تغییر به تم تاریک");
      }
    });
  }
  function toggleTheme() {
    const next = document.documentElement.dataset.theme === "dark" ? "" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("tf-dir-a-theme", next === "dark" ? "dark" : "light"); } catch (e) {}
    syncThemeControls();
  }

  let toastTimer = null;
  function toast(message) {
    const el = $("#toast");
    el.textContent = message;
    el.classList.add("is-on");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("is-on"), 2600);
  }

  function moveSelection(delta) {
    const list = filtered();
    if (!list.length) return;
    let idx = list.findIndex((p) => p.key === state.selected);
    if (idx === -1) idx = delta > 0 ? 0 : list.length - 1;
    else idx = Math.min(list.length - 1, Math.max(0, idx + delta));
    state.selected = list[idx].key;
    renderTimeline();
    renderReader(true);
    requestAnimationFrame(() => {
      const item = $(`.tl-item[data-key="${state.selected}"]`);
      item?.scrollIntoView({ block: "nearest", behavior: reduced() ? "auto" : "smooth" });
    });
  }

  /* ---------- Events ---------- */
  $("#sidebar").addEventListener("click", (event) => {
    const view = event.target.closest("#view-list [data-view]");
    if (view) { setView(view.dataset.view, true); return; }
    const channel = event.target.closest("#channel-list [data-channel]");
    if (channel) { setChannel(Number(channel.dataset.channel), true); return; }
    const category = event.target.closest("#category-list [data-category]");
    if (category) { setCategory(Number(category.dataset.category), true); return; }
    const info = event.target.closest("[data-info]");
    if (info) { openInfo(info.dataset.info); }
  });

  $$(".chips [data-view]").forEach((btn) => {
    btn.addEventListener("click", () => setView(btn.dataset.view));
  });

  $("#timeline-list").addEventListener("click", (event) => {
    const reset = event.target.closest('[data-action="reset-filters"]');
    if (reset) { resetFeed(); return; }
    const item = event.target.closest(".tl-item[data-key]");
    if (item) selectPost(item.dataset.key);
  });
  $("#timeline-list").addEventListener("keydown", (event) => {
    const item = event.target.closest(".tl-item[data-key]");
    if (item && (event.key === "Enter" || event.key === " ")) {
      event.preventDefault();
      selectPost(item.dataset.key);
    }
  });

  $("#reader-bookmark").addEventListener("click", () => toggleBookmark(state.selected));
  $("#reader-read").addEventListener("click", () => toggleRead(state.selected));
  $("#reader-back").addEventListener("click", closeReader);

  $("#open-drawer").addEventListener("click", (event) => openDrawer(event.currentTarget));
  $("#close-drawer").addEventListener("click", () => closeDrawer(true));
  $("#scrim").addEventListener("click", () => closeDrawer(true));
  $("#start-review").addEventListener("click", startReview);
  $("#mark-all").addEventListener("click", markAllRead);

  $$(".tabbar [data-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = btn.dataset.tab;
      if (tab === "feed") {
        document.body.classList.remove("reader-open");
        resetFeed();
        $("#timeline-scroll").scrollTop = 0;
      } else if (tab === "bookmarks") {
        document.body.classList.remove("reader-open");
        setView("bookmarks");
        $("#timeline-scroll").scrollTop = 0;
      } else if (tab === "channels") {
        if (document.body.classList.contains("sidebar-open")) closeDrawer(true);
        else openDrawer(btn);
      } else if (tab === "more") {
        openInfo("more");
      }
    });
  });

  $("#info-close").addEventListener("click", () => $("#info-dialog").close());
  $("#info-dialog").addEventListener("click", (event) => {
    if (event.target === $("#info-dialog")) $("#info-dialog").close();
  });

  $("#open-search").addEventListener("click", openSearch);
  $("#open-search-narrow").addEventListener("click", openSearch);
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

  document.addEventListener("click", (event) => {
    const themeBtn = event.target.closest("[data-theme-toggle]");
    if (themeBtn) toggleTheme();
  });

  document.addEventListener("keydown", (event) => {
    const typing = event.target instanceof Element && event.target.closest("input, textarea, select, [contenteditable='true']");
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
    if (event.key === "Escape" && !document.querySelector("dialog[open]") && document.body.classList.contains("sidebar-open")) {
      closeDrawer(true);
      return;
    }
    if (typing || event.ctrlKey || event.metaKey || event.altKey) return;
    if (document.querySelector("dialog[open]")) return;
    const key = event.key.length === 1 ? event.key.toLowerCase() : event.key;
    if (key === "j" || event.key === "ArrowDown") { event.preventDefault(); moveSelection(1); }
    else if (key === "k" || event.key === "ArrowUp") { event.preventDefault(); moveSelection(-1); }
    else if (key === "e") { event.preventDefault(); toggleRead(state.selected); }
    else if (key === "b") { event.preventDefault(); toggleBookmark(state.selected); }
    else if (key === "o") {
      const post = byKey.get(state.selected);
      if (post?.tg) window.open(post.tg, "_blank", "noopener,noreferrer");
    }
  });

  /* ---------- Init ---------- */
  renderAll(true);
  if (params.get("reader") === "1" && isPhone()) document.body.classList.add("reader-open");
})();
