/* Direction B — «صفحهٔ اول» interactions (vanilla JS, no dependencies) */
(() => {
  "use strict";

  const { posts: seed, channels, categories, channelById, categoryById } = window.TF;
  const posts = seed.map((p) => ({ ...p, unread: Boolean(p.unread), bookmarked: Boolean(p.bookmarked) }));
  const byKey = new Map(posts.map((p) => [p.key, p]));
  const params = new URLSearchParams(location.search);
  const state = {
    topic: "all",
    channel: null,
    current: null,
    selected: null,
    expanded: false,
  };

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const fa = (n) => new Intl.NumberFormat("fa-IR").format(n);
  const pad2 = (n) => fa(n).padStart(2, "۰");
  const esc = (value) =>
    String(value ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
  const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

  const ICON = {
    bookmark: '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path d="M6.5 4.5h11v16l-5.5-3.8-5.5 3.8z"/></svg>',
    external: '<svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true"><path d="M14 5h5v5M19 5l-8 8M11 6H6.5A1.5 1.5 0 0 0 5 7.5v10A1.5 1.5 0 0 0 6.5 19h10a1.5 1.5 0 0 0 1.5-1.5V14"/></svg>',
    check: '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path d="m5 12.5 4.2 4.2L19 7"/></svg>',
    bookmarkSmall: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.5 4.5h11v16l-5.5-3.8-5.5 3.8z"/></svg>',
  };
  const TOPICS = [
    { id: "all", label: "همه" },
    { id: "cat:1", label: "فناوری" },
    { id: "cat:2", label: "خواندنی‌ها" },
    { id: "cat:3", label: "روزمره" },
    { id: "bm", label: "نشان‌شده‌ها" },
  ];
  const MORE_PAGE = 6;

  function when(post) {
    return `${post.day === "today" ? "امروز" : "دیروز"}، ${post.time}`;
  }
  function unreadCount() {
    return posts.filter((p) => p.unread).length;
  }
  function filtered() {
    let list = posts;
    if (state.channel != null) list = list.filter((p) => p.channelId === state.channel);
    if (state.topic === "bm") list = list.filter((p) => p.bookmarked);
    if (state.topic.startsWith("cat:")) {
      const catId = Number(state.topic.slice(4));
      list = list.filter((p) => channelById[p.channelId].categoryId === catId);
    }
    return list;
  }
  function filterName() {
    if (state.channel != null) return channelById[state.channel].title;
    if (state.topic === "bm") return "نشان‌شده‌ها";
    if (state.topic.startsWith("cat:")) return categoryById[Number(state.topic.slice(4))].name;
    return "همهٔ پیام‌ها";
  }
  function contentBlocks(post) {
    return post.body.filter((block, i) => !(i === 0 && block.type === "p" && block.text.trim() === post.title.trim()));
  }
  function firstParagraph(post) {
    const blocks = contentBlocks(post);
    const block = blocks.find((b) => b.type === "p" || b.type === "quote") || blocks.find((b) => b.type === "list");
    if (!block) return post.dek;
    if (block.type === "list") return block.items.slice(0, 2).join(" · ");
    return block.text;
  }
  function bodyHtml(post) {
    return contentBlocks(post)
      .map((block) => {
        if (block.type === "list") return `<ul>${block.items.map((item) => `<li>${esc(item)}</li>`).join("")}</ul>`;
        if (block.type === "quote") return `<blockquote>${esc(block.text)}</blockquote>`;
        return `<p>${esc(block.text)}</p>`;
      })
      .join("");
  }
  function mediaHtml(post, classes) {
    if (!post.media.length) return "";
    if (post.media.length === 1) {
      const m = post.media[0];
      const tall = m.h / m.w > 1.05;
      return `<figure class="${classes.single}${tall ? ` ${classes.tall}` : ""}">
        <img src="${esc(m.src)}" alt="${esc(m.alt)}" width="${m.w}" height="${m.h}" decoding="async">
      </figure>`;
    }
    return `<div class="${classes.gallery}">${post.media
      .map((m) => `<img src="${esc(m.src)}" alt="${esc(m.alt)}" width="${m.w}" height="${m.h}" loading="lazy" decoding="async">`)
      .join("")}</div>`;
  }

  /* ---------- Topics & channels ---------- */
  function renderTopics() {
    $$("#topic-tabs [data-topic]").forEach((btn) => {
      const active = state.channel == null && state.topic === btn.dataset.topic;
      btn.classList.toggle("is-active", active);
      if (active) btn.setAttribute("aria-current", "true");
      else btn.removeAttribute("aria-current");
    });
  }

  function renderChannelStrip() {
    const strip = $("#channel-strip");
    const allActive = state.channel == null;
    let html = `<span class="strip-label">کانال‌ها</span>
      <button type="button" class="chan-chip${allActive ? " is-active" : ""}" data-channel=""${allActive ? ' aria-pressed="true"' : ' aria-pressed="false"'}>همهٔ کانال‌ها</button>`;
    html += channels
      .map((c) => {
        const unread = posts.filter((p) => p.channelId === c.id && p.unread).length;
        const active = state.channel === c.id;
        return `<button type="button" class="chan-chip${active ? " is-active" : ""}" data-channel="${c.id}" aria-pressed="${active}" title="${esc(c.title)}">
          <img src="${esc(c.avatar)}" alt="" width="21" height="21" loading="lazy">
          <span>${esc(c.short)}</span>${unread ? `<span class="mini-count">${fa(unread)}</span>` : ""}
        </button>`;
      })
      .join("");
    strip.innerHTML = html;
  }

  /* ---------- Lead + more ---------- */
  function emptyHtml() {
    let title = "پیامی در این بخش نیست";
    let text = "فیلتر فعلی نتیجه‌ای ندارد.";
    if (state.topic === "bm") {
      title = "هنوز پیامی نشان نشده است";
      text = "با دکمهٔ نشان در خواننده یا فهرست، پیام‌ها را برای بعد نگه دارید.";
    } else if (state.channel != null) {
      title = "در این کانال پیامی در این بخش نیست";
      text = "این کانال هنوز در این نما پیامی ندارد. فیلتر را بردارید یا کانال دیگری را ببینید.";
    } else if (state.topic.startsWith("cat:")) {
      title = `در دستهٔ «${categoryById[Number(state.topic.slice(4))].name}» پیامی نیست`;
      text = "کانال‌های این دسته هنوز پیامی در این نما ندارند.";
    }
    return `<div class="empty">
      <h2>${esc(title)}</h2>
      <p>${esc(text)}</p>
      <button type="button" class="btn btn-solid" data-action="reset-filters">نمایش همهٔ پیام‌ها</button>
    </div>`;
  }

  function leadHtml(post) {
    const ch = channelById[post.channelId];
    const cat = categoryById[ch.categoryId];
    const unread = post.unread;
    return `<article class="lead" data-lead="${post.key}">
      <div class="lead-kicker">
        <span class="flag">گزارش اصلی</span>
        <img src="${esc(ch.avatar)}" alt="" width="22" height="22">
        <b dir="auto">${esc(ch.title)}</b>
        <i aria-hidden="true">·</i><span>${esc(cat.name)}</span>
        <i aria-hidden="true">·</i><span>${when(post)}${unread ? " · تازه" : ""}</span>
      </div>
      <h1 class="lead-title"><button type="button" class="lead-title-btn" data-open="${post.key}">${esc(post.title)}</button></h1>
      <p class="lead-dek">${esc(post.dek)}</p>
      ${mediaHtml(post, { single: "lead-figure", tall: "is-tall", gallery: "lead-figure sheet-gallery" })}
      <p class="lead-excerpt">${esc(firstParagraph(post))}</p>
      <div class="lead-actions">
        <button type="button" class="btn btn-solid" data-open="${post.key}">خواندن گزارش</button>
        <button type="button" class="btn btn-line${post.bookmarked ? " is-bm" : ""}" data-bookmark="${post.key}" aria-pressed="${post.bookmarked}">
          ${ICON.bookmark}<span>${post.bookmarked ? "نشان‌شده" : "نشان کردن"}</span>
        </button>
        <button type="button" class="btn btn-line${!unread ? " is-read" : ""}" data-read="${post.key}" aria-pressed="${!unread}">
          ${ICON.check}<span>${unread ? "خواندم" : "خوانده شد"}</span>
        </button>
        <span class="spacer"></span>
        ${post.tg ? `<a class="btn btn-quiet" href="${esc(post.tg)}" target="_blank" rel="noopener noreferrer">${ICON.external}<span>در تلگرام</span></a>` : ""}
      </div>
    </article>`;
  }

  function storyHtml(post, rank) {
    const ch = channelById[post.channelId];
    const cat = categoryById[ch.categoryId];
    const thumb = post.media[0];
    const classes = ["story"];
    if (!post.unread) classes.push("is-read");
    if (state.current === post.key) classes.push("is-current");
    const label = `${post.unread ? "خوانده‌نشده: " : ""}${post.title} — ${ch.title}`;
    return `<article class="${classes.join(" ")}" data-key="${post.key}" aria-label="${esc(label)}">
      <div class="story-inner">
        <span class="story-rank" aria-hidden="true">${pad2(rank)}</span>
        <div class="story-main">
          <div class="story-meta">
            <span class="unread-mark" aria-hidden="true"></span>
            <img src="${esc(ch.avatar)}" alt="" width="18" height="18" loading="lazy">
            <b>${esc(ch.short)}</b><span>${esc(cat.name)}</span><span>· ${esc(post.time)}</span>
            ${post.bookmarked ? `<span class="story-bm" role="img" aria-label="نشان‌شده">${ICON.bookmarkSmall}</span>` : ""}
          </div>
          <button type="button" class="story-title" data-open="${post.key}">${esc(post.title)}</button>
          <p class="story-dek">${esc(post.dek)}</p>
        </div>
        ${thumb ? `<img class="story-thumb" src="${esc(thumb.src)}" alt="${esc(thumb.alt)}" width="92" height="70" loading="lazy" decoding="async">` : ""}
      </div>
    </article>`;
  }

  function renderFront() {
    const list = filtered();
    const leadEl = $("#lead");
    const moreSection = $("#more-section");
    const listEl = $("#story-list");
    const moreBtn = $("#load-more");

    if (!list.length) {
      leadEl.innerHTML = emptyHtml();
      moreSection.hidden = true;
      listEl.innerHTML = "";
      moreBtn.hidden = true;
      return;
    }
    const [lead, ...rest] = list;
    leadEl.innerHTML = leadHtml(lead);
    if (!rest.length) {
      moreSection.hidden = true;
      listEl.innerHTML = "";
      moreBtn.hidden = true;
      return;
    }
    moreSection.hidden = false;
    const limit = state.expanded ? rest.length : MORE_PAGE;
    const visible = rest.slice(0, limit);
    listEl.innerHTML = visible.map((p, i) => storyHtml(p, i + 2)).join("");
    $("#more-count").textContent = `${fa(rest.length)} پیام دیگر`;
    moreBtn.hidden = rest.length <= MORE_PAGE;
    moreBtn.textContent = state.expanded ? "نمایش کمتر" : `نمایش همهٔ پیام‌های این بخش (${fa(rest.length)})`;
  }

  /* ---------- Rail ---------- */
  function renderRail() {
    const chanHtml = channels
      .map((c) => {
        const unread = posts.filter((p) => p.channelId === c.id && p.unread).length;
        const active = state.channel === c.id;
        return `<button type="button" class="rail-channel${active ? " is-active" : ""}" data-channel="${c.id}" aria-pressed="${active}">
          <img src="${esc(c.avatar)}" alt="" width="28" height="28" loading="lazy">
          <span class="name" dir="auto">${esc(c.title)}</span>
          <span class="num${unread ? " fresh" : ""}">${unread ? `${fa(unread)} تازه` : "خوانده"}</span>
        </button>`;
      })
      .join("");
    $("#rail-channels").innerHTML = chanHtml + (state.channel != null ? `<button type="button" class="text-link rail-clear" data-channel="">نمایش همهٔ کانال‌ها</button>` : "");

    $("#rail-latest").innerHTML = posts
      .slice(0, 5)
      .map((p, i) => {
        const ch = channelById[p.channelId];
        return `<li><button type="button" data-open="${p.key}">
          <span class="n" aria-hidden="true">${fa(i + 1)}</span>
          <span class="t">${esc(p.title)}<span class="m">${esc(ch.short)} · ${esc(p.time)}</span></span>
        </button></li>`;
      })
      .join("");
  }

  /* ---------- Digest & chrome ---------- */
  function renderDigest() {
    const unread = unreadCount();
    $("#digest-text").textContent = unread
      ? `${fa(unread)} پیام تازه از ${fa(posts.length)} پیام؛ حدود ${fa(Math.max(1, Math.round(unread * 0.7)))} دقیقه برای مرور.`
      : "همه‌چیز خوانده شده است.";
    $$("#start-review, #rail-mark-all, #bar-mark-all, #more-start-review, #more-mark-all").forEach((btn) => {
      btn.disabled = unread === 0;
    });
  }

  function renderChrome() {
    const list = filtered();
    $("#bar-count").textContent = list.length ? `${fa(list.length)} پیام · ${filterName()}` : `بدون پیام · ${filterName()}`;
    renderTopics();
    renderChannelStrip();
    renderDigest();

    const channelsOpen = $("#channels-dialog").open;
    const moreOpen = $("#more-dialog").open;
    $$(".bottombar [data-mobile]").forEach((btn) => {
      const m = btn.dataset.mobile;
      let active = false;
      if (m === "home") active = state.channel == null && state.topic === "all" && !channelsOpen && !moreOpen;
      if (m === "channels") active = channelsOpen || state.channel != null;
      if (m === "bookmarks") active = state.topic === "bm" && !channelsOpen && !moreOpen;
      if (m === "more") active = moreOpen;
      btn.classList.toggle("is-active", active);
      if (active) btn.setAttribute("aria-current", "page");
      else btn.removeAttribute("aria-current");
    });
  }

  function renderChannelsPicker() {
    const rows = [`<button type="button" class="rail-channel${state.channel == null ? " is-active" : ""}" data-pick-channel="">
        <span class="name">همهٔ کانال‌ها</span><span class="num">${fa(posts.length)} پیام</span>
      </button>`]
      .concat(
        channels.map((c) => {
          const unread = posts.filter((p) => p.channelId === c.id && p.unread).length;
          return `<button type="button" class="rail-channel${state.channel === c.id ? " is-active" : ""}" data-pick-channel="${c.id}">
            <img src="${esc(c.avatar)}" alt="" width="28" height="28" loading="lazy">
            <span class="name" dir="auto">${esc(c.title)}</span>
            <span class="num${unread ? " fresh" : ""}">${unread ? `${fa(unread)} تازه` : "خوانده"}</span>
          </button>`;
        }),
      );
    $("#channels-picker").innerHTML = rows.join("");
  }

  function renderAll(resetSheetScroll = false) {
    renderFront();
    renderRail();
    renderChrome();
    renderChannelsPicker();
    syncThemeControls();
    if ($("#reader-dialog").open) renderSheet(resetSheetScroll);
  }

  /* ---------- Reader sheet ---------- */
  const readerDialog = $("#reader-dialog");

  function renderSheet(resetScroll = false) {
    const post = byKey.get(state.selected);
    if (!post) return;
    const ch = channelById[post.channelId];
    const cat = categoryById[ch.categoryId];

    const bm = $("#sheet-bookmark");
    bm.setAttribute("aria-pressed", String(post.bookmarked));
    bm.setAttribute("aria-label", post.bookmarked ? "برداشتن نشان از پیام" : "نشان کردن پیام");
    bm.title = post.bookmarked ? "برداشتن نشان" : "نشان کردن";
    bm.querySelector(".label").textContent = post.bookmarked ? "نشان‌شده" : "نشان";

    const rd = $("#sheet-read");
    rd.setAttribute("aria-pressed", String(!post.unread));
    rd.setAttribute("aria-label", post.unread ? "علامت‌گذاری به‌عنوان خوانده‌شده" : "علامت‌گذاری به‌عنوان خوانده‌نشده");
    rd.title = post.unread ? "خواندم" : "خوانده شد";
    rd.querySelector(".label").textContent = post.unread ? "خواندم" : "خوانده شد";

    const tg = $("#sheet-tg");
    if (post.tg) {
      tg.href = post.tg;
      tg.hidden = false;
    } else {
      tg.removeAttribute("href");
      tg.hidden = true;
    }

    const countLabel = post.media.length > 1 ? `${fa(post.media.length)} تصویر` : post.media.length === 1 ? "یک تصویر" : "پیام متنی";
    const links = post.links.length
      ? `<div class="sheet-links">
          <div class="sheet-links-label">پیوندهای این پیام</div>
          ${post.links.map((l) => `<a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">${esc(l.label)}${ICON.external}</a>`).join("")}
        </div>`
      : "";

    $("#sheet-article").innerHTML = `
      <header>
        <div class="sheet-kicker">
          <img src="${esc(ch.avatar)}" alt="" width="24" height="24">
          <b dir="auto">${esc(ch.title)}</b><i aria-hidden="true">·</i><span>${esc(cat.name)}</span>
          <i aria-hidden="true">·</i><span>${when(post)}</span><i aria-hidden="true">·</i><span>${countLabel}</span>
        </div>
        <h2 class="sheet-title" id="sheet-title" tabindex="-1">${esc(post.title)}</h2>
        <p class="sheet-dek">${esc(post.dek)}</p>
      </header>
      ${mediaHtml(post, { single: "sheet-figure", tall: "is-tall", gallery: "sheet-gallery" })}
      <div class="sheet-body">${bodyHtml(post)}</div>
      ${links}
      <footer class="sheet-foot">
        <span>منتشرشده در کانال ${esc(ch.title)}</span>
        ${post.tg ? `<a href="${esc(post.tg)}" target="_blank" rel="noopener noreferrer">مشاهده در تلگرام${ICON.external}</a>` : ""}
      </footer>`;
    if (resetScroll) $("#sheet-scroll").scrollTop = 0;
  }

  function openSheet(key) {
    if (!byKey.has(key)) return;
    state.selected = key;
    renderSheet(true);
    if (!readerDialog.open) readerDialog.showModal();
    requestAnimationFrame(() => {
      const title = $("#sheet-title");
      title?.focus({ preventScroll: true });
    });
  }

  /* ---------- Filters ---------- */
  function setTopic(topic) {
    if (!TOPICS.some((t) => t.id === topic)) return;
    state.topic = topic;
    state.channel = null;
    state.current = null;
    state.expanded = false;
    renderAll();
  }
  function setChannel(id) {
    if (id !== "" && !channelById[Number(id)]) return;
    state.channel = id === "" ? null : Number(id);
    state.topic = "all";
    state.current = null;
    state.expanded = false;
    renderAll();
    window.scrollTo({ top: 0, behavior: "auto" });
  }
  function resetFilters() {
    state.topic = "all";
    state.channel = null;
    state.current = null;
    state.expanded = false;
    renderAll();
  }

  /* ---------- Actions ---------- */
  function toggleBookmark(key) {
    const post = byKey.get(key);
    if (!post) return;
    post.bookmarked = !post.bookmarked;
    if (state.topic === "bm" && !post.bookmarked && state.current === key) state.current = null;
    renderAll();
    if (!readerDialog.open) toast(post.bookmarked ? "به نشان‌شده‌ها افزوده شد" : "از نشان‌شده‌ها برداشته شد");
  }
  function toggleRead(key) {
    const post = byKey.get(key);
    if (!post) return;
    post.unread = !post.unread;
    renderAll();
    if (!readerDialog.open) toast(post.unread ? "به خوانده‌نشده‌ها برگشت" : "خوانده‌شده علامت خورد");
  }
  function markAllRead() {
    const count = unreadCount();
    if (!count) {
      toast("خوانده‌نشده‌ای نیست");
      return;
    }
    posts.forEach((p) => { p.unread = false; });
    renderAll();
    toast(`${fa(count)} پیام خوانده‌شده علامت خورد`);
  }
  function startReview() {
    const next = [...posts].reverse().find((p) => p.unread);
    if (!next) {
      toast("خوانده‌نشده‌ای نیست");
      return;
    }
    state.topic = "all";
    state.channel = null;
    state.current = null;
    state.expanded = false;
    renderAll();
    openSheet(next.key);
    toast("مرور از قدیمی‌ترین پیام خوانده‌نشده شروع شد");
  }

  function moveCurrent(delta) {
    const list = filtered();
    const rest = state.expanded ? list.slice(1) : list.slice(1, 1 + MORE_PAGE);
    if (!rest.length) return;
    const keys = rest.map((p) => p.key);
    let idx = keys.indexOf(state.current);
    if (idx === -1) idx = delta > 0 ? 0 : keys.length - 1;
    else idx = Math.min(keys.length - 1, Math.max(0, idx + delta));
    state.current = keys[idx];
    $$("#story-list .story").forEach((el) => el.classList.toggle("is-current", el.dataset.key === state.current));
    const el = $(`#story-list .story[data-key="${state.current}"]`);
    el?.scrollIntoView({ block: "nearest", behavior: reduced() ? "auto" : "smooth" });
  }

  function focusSoon(target) {
    requestAnimationFrame(() => {
      const el = typeof target === "string" ? $(target) : target;
      el?.focus({ preventScroll: true });
    });
  }

  /* ---------- Theme ---------- */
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
    try { localStorage.setItem("tf-dir-b-theme", next === "dark" ? "dark" : "light"); } catch (e) {}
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
      $("#search-label").textContent = "تازه‌ترین خبرها";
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
    $$(".mini-dialog[open]").forEach((d) => d.close());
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
    openSheet(key);
  }

  /* ---------- Events: topics, channels, stories ---------- */
  $("#topic-tabs").addEventListener("click", (event) => {
    const btn = event.target.closest("[data-topic]");
    if (btn) setTopic(btn.dataset.topic);
  });
  $("#channel-strip").addEventListener("click", (event) => {
    const btn = event.target.closest("[data-channel]");
    if (btn) setChannel(btn.dataset.channel);
  });
  $("#rail-channels").addEventListener("click", (event) => {
    const btn = event.target.closest("[data-channel]");
    if (btn) setChannel(btn.dataset.channel);
  });
  $("#channels-picker").addEventListener("click", (event) => {
    const btn = event.target.closest("[data-pick-channel]");
    if (!btn) return;
    const value = btn.dataset.pickChannel;
    $("#channels-dialog").close();
    setChannel(value);
  });
  $("#rail-latest").addEventListener("click", (event) => {
    const btn = event.target.closest("[data-open]");
    if (btn) openSheet(btn.dataset.open);
  });

  $("#lead").addEventListener("click", (event) => {
    const open = event.target.closest("[data-open]");
    if (open) { openSheet(open.dataset.open); return; }
    const bm = event.target.closest("[data-bookmark]");
    if (bm) {
      const key = bm.dataset.bookmark;
      toggleBookmark(key);
      requestAnimationFrame(() => $(`#lead [data-bookmark="${key}"]`)?.focus({ preventScroll: true }));
      return;
    }
    const rd = event.target.closest("[data-read]");
    if (rd) {
      const key = rd.dataset.read;
      toggleRead(key);
      requestAnimationFrame(() => $(`#lead [data-read="${key}"]`)?.focus({ preventScroll: true }));
      return;
    }
    const reset = event.target.closest('[data-action="reset-filters"]');
    if (reset) resetFilters();
  });
  $("#story-list").addEventListener("click", (event) => {
    const open = event.target.closest("[data-open]");
    if (open) { openSheet(open.dataset.open); return; }
    if (event.target.closest("button, a")) return;
    const row = event.target.closest(".story[data-key]");
    if (row) openSheet(row.dataset.key);
  });
  $("#load-more").addEventListener("click", () => {
    state.expanded = !state.expanded;
    renderFront();
    if (!state.expanded) $("#more-title").scrollIntoView({ block: "start", behavior: reduced() ? "auto" : "smooth" });
  });
  $("#bar-mark-all").addEventListener("click", markAllRead);
  $("#rail-mark-all").addEventListener("click", markAllRead);
  $("#start-review").addEventListener("click", startReview);
  $("#more-start-review").addEventListener("click", () => {
    $("#more-dialog").close();
    startReview();
  });
  $("#more-mark-all").addEventListener("click", markAllRead);

  /* ---------- Reader sheet controls ---------- */
  $("#sheet-close").addEventListener("click", () => readerDialog.close());
  $("#sheet-bookmark").addEventListener("click", () => toggleBookmark(state.selected));
  $("#sheet-read").addEventListener("click", () => toggleRead(state.selected));
  readerDialog.addEventListener("click", (event) => {
    if (event.target === readerDialog) readerDialog.close();
  });
  readerDialog.addEventListener("close", renderChrome);

  /* ---------- Search events ---------- */
  $("#open-search-mast").addEventListener("click", openSearch);
  $("#search-close").addEventListener("click", closeSearch);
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

  /* ---------- Mini dialogs & bottom bar ---------- */
  $$("[data-close-dialog]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const d = document.getElementById(btn.dataset.closeDialog);
      if (d?.open) d.close();
    });
  });
  ["channels-dialog", "more-dialog"].forEach((id) => {
    const d = document.getElementById(id);
    d.addEventListener("click", (event) => { if (event.target === d) d.close(); });
    d.addEventListener("close", renderChrome);
  });

  $$(".bottombar [data-mobile]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const m = btn.dataset.mobile;
      const channelsDialog = $("#channels-dialog");
      const moreDialog = $("#more-dialog");
      if (m === "home") {
        if (channelsDialog.open) channelsDialog.close();
        if (moreDialog.open) moreDialog.close();
        resetFilters();
        window.scrollTo({ top: 0, behavior: "auto" });
      } else if (m === "channels") {
        if (moreDialog.open) moreDialog.close();
        if (channelsDialog.open) channelsDialog.close();
        else {
          renderChannelsPicker();
          channelsDialog.showModal();
          renderChrome();
        }
      } else if (m === "bookmarks") {
        if (channelsDialog.open) channelsDialog.close();
        if (moreDialog.open) moreDialog.close();
        setTopic("bm");
        window.scrollTo({ top: 0, behavior: "auto" });
      } else if (m === "more") {
        if (channelsDialog.open) channelsDialog.close();
        if (moreDialog.open) moreDialog.close();
        else {
          moreDialog.showModal();
          renderChrome();
        }
      }
    });
  });

  /* ---------- Theme & global keyboard ---------- */
  document.addEventListener("click", (event) => {
    const themeBtn = event.target.closest("[data-theme-toggle]");
    if (themeBtn) toggleTheme();
  });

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
    else if (event.key === "Enter" && state.current) { event.preventDefault(); openSheet(state.current); }
    else if (key === "e" && state.current) { event.preventDefault(); toggleRead(state.current); }
    else if (key === "b" && state.current) { event.preventDefault(); toggleBookmark(state.current); }
    else if (key === "o" && state.current) {
      const post = byKey.get(state.current);
      if (post?.tg) window.open(post.tg, "_blank", "noopener,noreferrer");
    }
  });

  /* ---------- Init ---------- */
  renderAll();
  if (params.get("dialog") === "search") openSearch();
  if (params.get("sheet") && byKey.has(params.get("sheet"))) openSheet(params.get("sheet"));
})();
