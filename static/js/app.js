/* ==========================================================================
   衡天⊙ PowerWiki — Client Interactive Engine v6.0（已恢复）
   主题切换由 theme.js 负责、静默离线由 pwa.js 负责；本文件只管站内交互：
   抽屉 / 搜索 / 量级筛选 / 角色筛选 / 文档阅读器 / 目录 / 回到顶部 / 滚动进度
   - Silent Browsing Cache (Scroll Position + Filter/Sort/View State Memory)
   - Smart Back Navigation Stack (Instant State Restoration on Return)
   - Standalone Character Pages (Zero Popup Modals)
   - 120fps rAF TOC ScrollSpy + Clean Scroll Lock Containment
   ========================================================================== */
(function () {
  "use strict";

  const STORAGE_KEYS = {
    theme: "pw_theme_v2",
    navStack: "pw_nav_stack_v6",
    pageCache: "pw_page_cache_v6",
    tierPrefs: "pw_tier_prefs_v6",
    charPrefs: "pw_char_prefs_v6",
    readerPrefs: "pw_reader_prefs_v6"
  };

  const ICONS = {
    sun: '<svg class="svg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>',
    moon: '<svg class="svg-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg>',
    arrowUpRight: '<svg class="svg-icon sm card-arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17L17 7"/><path d="M7 7h10v10"/></svg>'
  };

  const ROOT_PREFIX = document.documentElement.getAttribute("data-root") || "./";
  const PAGE_ID = document.documentElement.getAttribute("data-page-id") || location.pathname;
  const PAGE_TITLE = document.title.replace(/\s*[·|-]\s*衡天.*$/, "").trim() || document.title;

  function storageFor(kind) {
    try {
      return kind === "session" ? window.sessionStorage : window.localStorage;
    } catch (_) {
      return null;
    }
  }

  function safeGetJSON(storage, key, fallback) {
    try {
      if (!storage) return fallback;
      const raw = storage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch (_) {
      return fallback;
    }
  }

  function safeSetJSON(storage, key, val) {
    try {
      if (!storage) return;
      storage.setItem(key, JSON.stringify(val));
    } catch (_) {}
  }

  function escapeHTML(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function resolveUrl(relPath) {
    if (!relPath) return ROOT_PREFIX + "index.html";
    if (/^(https?:)?\/\//.test(relPath) || relPath.startsWith("#")) return relPath;
    const cleanRoot = ROOT_PREFIX.endsWith("/") ? ROOT_PREFIX : ROOT_PREFIX + "/";
    return cleanRoot + relPath.replace(/^\.\//, "");
  }

  function formatEvidenceBadges(text) {
    return escapeHTML(text)
      .replace(/〔实〕/g, '<span class="ev-badge ev-confirmed">〔实〕</span>')
      .replace(/〔下〕/g, '<span class="ev-badge ev-lower">〔下〕</span>')
      .replace(/〔推〕/g, '<span class="ev-badge ev-inferred">〔推〕</span>')
      .replace(/〔隐〕/g, '<span class="ev-badge ev-hidden">〔隐〕</span>')
      .replace(/〔缺〕/g, '<span class="ev-badge ev-missing">〔缺〕</span>');
  }

  /* --------------------------------------------------------------------------
     1. Scroll Lock & Drawer/Modal Backdrop Sync
     -------------------------------------------------------------------------- */
  function syncScrollLock() {
    const anyModalOpen = Boolean(document.querySelector(".modal-backdrop.open"));
    const drawer = document.getElementById("site-drawer");
    const sidebar = document.getElementById("doc-sidebar");
    const drawerBackdrop = document.getElementById("drawer-backdrop");
    const menuBtn = document.getElementById("mobile-menu-btn");

    const navOpen = Boolean(drawer && drawer.classList.contains("open"));
    const tocOpen = Boolean(sidebar && sidebar.classList.contains("drawer-open"));

    if (drawer) drawer.setAttribute("aria-hidden", navOpen ? "false" : "true");
    if (menuBtn) menuBtn.setAttribute("aria-expanded", navOpen ? "true" : "false");
    if (drawerBackdrop) {
      drawerBackdrop.classList.toggle("open", navOpen || tocOpen);
    }
    document.body.classList.toggle("is-scroll-locked", anyModalOpen || navOpen || tocOpen);
  }

  function closeAllDrawersAndModals() {
    document.querySelectorAll(".modal-backdrop.open").forEach((m) => m.classList.remove("open"));
    const drawer = document.getElementById("site-drawer");
    if (drawer) drawer.classList.remove("open");
    const sidebar = document.getElementById("doc-sidebar");
    if (sidebar) sidebar.classList.remove("drawer-open");
    syncScrollLock();
  }

  function scrollToElementWithOffset(el, smooth) {
    if (!el) return;
    const header = document.querySelector(".site-header");
    const alphaBar = document.querySelector(".alpha-bar.visible");
    const headerH = header ? header.getBoundingClientRect().height : 60;
    const alphaH = alphaBar ? alphaBar.getBoundingClientRect().height + 10 : 0;
    const targetY = Math.max(0, el.getBoundingClientRect().top + window.scrollY - headerH - alphaH - 16);
    window.scrollTo({ top: targetY, behavior: smooth ? "smooth" : "auto" });
  }

  /* --------------------------------------------------------------------------
     2. Mobile Menu
     -------------------------------------------------------------------------- */
  function initMobileNav() {
    const btn = document.getElementById("mobile-menu-btn");
    const drawer = document.getElementById("site-drawer");
    const closeBtn = document.getElementById("site-drawer-close");
    const drawerBackdrop = document.getElementById("drawer-backdrop");

    window.__PW_CLOSE_ALL__ = closeAllDrawersAndModals;
    window.__PW_SYNC_LOCK__ = syncScrollLock;

    if (drawerBackdrop && drawerBackdrop.dataset.bound !== "1") {
      drawerBackdrop.dataset.bound = "1";
      drawerBackdrop.addEventListener("click", closeAllDrawersAndModals);
    }

    if (closeBtn && closeBtn.dataset.bound !== "1") {
      closeBtn.dataset.bound = "1";
      closeBtn.addEventListener("click", closeAllDrawersAndModals);
    }

    if (btn && drawer && btn.dataset.navBound !== "1") {
      btn.dataset.navBound = "1";
      btn.addEventListener("click", (e) => {
        e.preventDefault();
        document.querySelectorAll(".modal-backdrop.open").forEach((m) => m.classList.remove("open"));
        const sidebar = document.getElementById("doc-sidebar");
        if (sidebar) sidebar.classList.remove("drawer-open");
        drawer.classList.toggle("open");
        syncScrollLock();
      });
    }

    if (drawer && drawer.dataset.linksBound !== "1") {
      drawer.dataset.linksBound = "1";
      drawer.querySelectorAll("a").forEach((link) => {
        link.addEventListener("click", () => {
          drawer.classList.remove("open");
          syncScrollLock();
        });
      });
    }

    window.addEventListener("pageshow", () => {
      closeAllDrawersAndModals();
    });

    // Esc closes whichever panel is on top, so a drawer never traps the page.
    document.addEventListener("keydown", (e) => {
      if (e.key !== "Escape") return;
      const openModal = document.querySelector(".modal-backdrop.open");
      if (openModal) return; // the search modal handles its own Esc.
      const sidebarOpen = document.getElementById("doc-sidebar")?.classList.contains("drawer-open");
      const navOpen = drawer && drawer.classList.contains("open");
      if (sidebarOpen || navOpen) {
        closeAllDrawersAndModals();
        if (sidebarOpen && document.getElementById("dock-toc-btn")) {
          document.getElementById("dock-toc-btn").focus();
        }
        if (navOpen) document.getElementById("mobile-menu-btn")?.focus();
      }
    });

    window.addEventListener("resize", () => {
      if (window.innerWidth > 1080) {
        if (drawer && drawer.classList.contains("open")) drawer.classList.remove("open");
        const sidebar = document.getElementById("doc-sidebar");
        if (sidebar && sidebar.classList.contains("drawer-open")) {
          sidebar.classList.remove("drawer-open");
        }
        syncScrollLock();
      }
    });
  }

  /* --------------------------------------------------------------------------
     3. Silent Browsing State Cache & Smart Back Navigation
     -------------------------------------------------------------------------- */
  function initBrowsingCacheAndBack() {
    const currentUrl = location.href.split("#")[0];
    let stack = safeGetJSON(storageFor("session"), STORAGE_KEYS.navStack, []);
    const pageCache = safeGetJSON(storageFor("session"), STORAGE_KEYS.pageCache, {});

    if (!location.hash && pageCache[PAGE_ID] && typeof pageCache[PAGE_ID].scrollY === "number") {
      const targetY = pageCache[PAGE_ID].scrollY;
      if (targetY > 0) {
        requestAnimationFrame(() => {
          window.scrollTo({ top: targetY, behavior: "auto" });
        });
      }
    }

    if (stack.length === 0 || stack[stack.length - 1].url !== currentUrl) {
      stack.push({ url: currentUrl, pageId: PAGE_ID, title: PAGE_TITLE });
      if (stack.length > 35) stack = stack.slice(-35);
      safeSetJSON(storageFor("session"), STORAGE_KEYS.navStack, stack);
    }

    const backTopBtn = document.getElementById("dock-top-btn");
    const syncTopBtn = () => {
      if (backTopBtn) {
        backTopBtn.classList.toggle("is-hidden", (window.scrollY || 0) < 260);
      }
    };
    syncTopBtn();

    let cacheTimer = null;
    const persistScroll = () => {
      cacheTimer = null;
      const map = safeGetJSON(storageFor("session"), STORAGE_KEYS.pageCache, {});
      map[PAGE_ID] = Object.assign(map[PAGE_ID] || {}, {
        scrollY: Math.round(window.scrollY || 0),
        ts: Date.now()
      });
      safeSetJSON(storageFor("session"), STORAGE_KEYS.pageCache, map);
    };

    window.addEventListener(
      "scroll",
      () => {
        syncTopBtn();
        if (!cacheTimer) {
          cacheTimer = setTimeout(persistScroll, 150);
        }
      },
      { passive: true }
    );

    window.addEventListener("pagehide", persistScroll);

    if (backTopBtn) {
      backTopBtn.addEventListener("click", () => {
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    }

    const backBtns = document.querySelectorAll(".js-smart-back");
    const prevEntry = stack.length >= 2 ? stack[stack.length - 2] : null;

    backBtns.forEach((btn) => {
      const labelSpan = btn.querySelector(".js-back-label");
      const fallbackRel = btn.getAttribute("data-fallback") || "index.html";
      const fallbackName = btn.getAttribute("data-fallback-name") || "首页";

      if (prevEntry && labelSpan) {
        const shortPrev =
          prevEntry.title.length > 10 ? prevEntry.title.slice(0, 10) + "…" : prevEntry.title;
        labelSpan.textContent = "返回 · " + shortPrev;
        btn.setAttribute("title", "返回上一页：" + prevEntry.title);
      } else if (labelSpan) {
        labelSpan.textContent = "返回" + fallbackName;
      }

      btn.addEventListener("click", (e) => {
        e.preventDefault();
        persistScroll();
        const curStack = safeGetJSON(storageFor("session"), STORAGE_KEYS.navStack, []);
        if (curStack.length >= 2) {
          curStack.pop();
          const target = curStack[curStack.length - 1];
          safeSetJSON(storageFor("session"), STORAGE_KEYS.navStack, curStack);
          location.href = target.url;
        } else {
          location.href = resolveUrl(fallbackRel);
        }
      });
    });
  }

  /* --------------------------------------------------------------------------
     4. Full-Text Document Reader (TOC ScrollSpy + Font/Wide Prefs)
     -------------------------------------------------------------------------- */
  function initDocumentReader() {
    const sidebar = document.getElementById("doc-sidebar");
    const tocNav = document.getElementById("toc-nav");
    const tocFilter = document.getElementById("toc-filter-input");
    const dockTocBtn = document.getElementById("dock-toc-btn");
    const mdBody = document.querySelector(".markdown-body");

    /* The chapter drawer sits inside <main>, which is its own stacking context.
       On touch layouts it is a fixed slide-over, so we lift it up to <body> to
       keep it above the page veil — otherwise the veil dims it and swallows
       every tap, which reads as "the button does nothing". */
    if (sidebar) {
      const sidebarHome = sidebar.parentElement;
      const sidebarAnchor = sidebar.nextElementSibling;
      const isDrawerMode = () => window.matchMedia("(max-width: 1080px)").matches;
      const portalSidebar = () => {
        if (isDrawerMode()) {
          if (sidebar.parentElement !== document.body) document.body.appendChild(sidebar);
        } else if (sidebar.parentElement === document.body && sidebarHome) {
          sidebarHome.insertBefore(sidebar, sidebarAnchor);
        }
      };
      portalSidebar();
      window.addEventListener("resize", portalSidebar);
      window.addEventListener("orientationchange", portalSidebar);
    }

    const storedPrefs = safeGetJSON(storageFor("local"), STORAGE_KEYS.readerPrefs, {});
    const storedFontSize = storedPrefs && typeof storedPrefs === "object" ? storedPrefs.fontSize : undefined;
    const parsedFontSize = Number(storedFontSize);
    const hasStoredFontSize = storedFontSize !== undefined && storedFontSize !== null && storedFontSize !== "" && Number.isFinite(parsedFontSize);
    const FONT_MIN = 13;
    const FONT_MAX = 24;
    const FONT_STEP = 1.5;
    const FONT_BASE = 15.5;
    const prefs = {
      fontSize: hasStoredFontSize ? Math.min(FONT_MAX, Math.max(FONT_MIN, parsedFontSize)) : FONT_BASE,
      wide: Boolean(storedPrefs && typeof storedPrefs === "object" && storedPrefs.wide)
    };

    const applyFontSize = () => {
      if (!mdBody) return;
      mdBody.style.setProperty("--doc-font-size", `${prefs.fontSize}px`);
      mdBody.style.setProperty("--doc-font-scale", (prefs.fontSize / FONT_BASE).toFixed(4));
    };
    applyFontSize();
    document.body.classList.toggle("wide-doc-mode", prefs.wide);

    const fontDecBtn = document.getElementById("doc-font-dec");
    const fontIncBtn = document.getElementById("doc-font-inc");
    const wideBtn = document.getElementById("doc-wide-toggle");
    const fontReadout = document.getElementById("doc-font-readout");
    const updateReaderControls = () => {
      if (fontDecBtn) fontDecBtn.disabled = prefs.fontSize <= FONT_MIN;
      if (fontIncBtn) fontIncBtn.disabled = prefs.fontSize >= FONT_MAX;
      if (fontReadout) fontReadout.textContent = `${prefs.fontSize.toFixed(1)}px`;
      if (wideBtn) {
        wideBtn.classList.toggle("active", prefs.wide);
        wideBtn.setAttribute("aria-pressed", String(prefs.wide));
      }
    };
    updateReaderControls();
    safeSetJSON(storageFor("local"), STORAGE_KEYS.readerPrefs, prefs);

    let rebuildTocOffsets = () => {};

    const setFontSize = (nextSize) => {
      prefs.fontSize = Math.min(FONT_MAX, Math.max(FONT_MIN, Number(nextSize.toFixed(1))));
      applyFontSize();
      updateReaderControls();
      safeSetJSON(storageFor("local"), STORAGE_KEYS.readerPrefs, prefs);
      rebuildTocOffsets();
    };
    if (fontDecBtn && mdBody) {
      fontDecBtn.addEventListener("click", () => setFontSize(prefs.fontSize - FONT_STEP));
    }
    if (fontIncBtn && mdBody) {
      fontIncBtn.addEventListener("click", () => setFontSize(prefs.fontSize + FONT_STEP));
    }
    if (wideBtn) {
      wideBtn.addEventListener("click", () => {
        prefs.wide = !prefs.wide;
        document.body.classList.toggle("wide-doc-mode", prefs.wide);
        updateReaderControls();
        safeSetJSON(storageFor("local"), STORAGE_KEYS.readerPrefs, prefs);
        rebuildTocOffsets();
      });
    }

    // On tablet/phone the rail floats, so it fades out while the page is being scrolled
    // and returns to full opacity as soon as the reader stops to look at the text.
    const readerRail = document.querySelector(".reader-rail");
    if (readerRail) {
      let railIdleTimer = 0;
      const fadeRail = () => {
        readerRail.classList.add("is-scrolling");
        window.clearTimeout(railIdleTimer);
        railIdleTimer = window.setTimeout(() => readerRail.classList.remove("is-scrolling"), 620);
      };
      window.addEventListener("scroll", fadeRail, { passive: true });
      readerRail.addEventListener("pointerdown", () => {
        window.clearTimeout(railIdleTimer);
        readerRail.classList.remove("is-scrolling");
      });
    }

    document.querySelectorAll(".heading-anchor").forEach((anchor) => {
      anchor.addEventListener("click", (e) => {
        e.preventDefault();
        const id = anchor.getAttribute("data-target-id");
        const url = location.href.split("#")[0] + "#" + id;
        history.replaceState(null, "", "#" + id);
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(url).catch(() => {});
        }
        const orig = anchor.textContent;
        anchor.textContent = "已复制";
        anchor.style.opacity = "1";
        setTimeout(() => {
          anchor.textContent = orig;
          anchor.style.opacity = "";
        }, 1200);
      });
    });

    if (!sidebar || !tocNav) return;

    const tocLinks = Array.from(tocNav.querySelectorAll(".toc-item"));
    let spyItems = [];
    let activeLink = null;
    let pointerInsideToc = false;

    tocNav.addEventListener("pointerenter", () => (pointerInsideToc = true));
    tocNav.addEventListener("pointerleave", () => (pointerInsideToc = false));

    rebuildTocOffsets = () => {
      const sy = window.scrollY || 0;
      spyItems = tocLinks
        .map((link) => {
          const id = link.getAttribute("href").replace(/^#/, "");
          const el = document.getElementById(id);
          return el ? { link, el, id, top: el.getBoundingClientRect().top + sy } : null;
        })
        .filter(Boolean);
    };
    rebuildTocOffsets();
    window.addEventListener("load", rebuildTocOffsets);
    window.addEventListener("resize", rebuildTocOffsets);

    if (typeof ResizeObserver !== "undefined" && mdBody) {
      let roTimer = null;
      const ro = new ResizeObserver(() => {
        if (roTimer) clearTimeout(roTimer);
        roTimer = setTimeout(rebuildTocOffsets, 120);
      });
      ro.observe(mdBody);
    }

    tocLinks.forEach((link) => {
      link.addEventListener("click", (e) => {
        const id = link.getAttribute("href").replace(/^#/, "");
        const targetEl = document.getElementById(id);
        if (targetEl) {
          e.preventDefault();
          sidebar.classList.remove("drawer-open");
          syncScrollLock();
          history.replaceState(null, "", "#" + id);
          scrollToElementWithOffset(targetEl, true);
        }
      });
    });

    let spyTicking = false;
    function runScrollSpy() {
      spyTicking = false;
      if (!spyItems.length) return;
      const scrollPos = (window.scrollY || 0) + 120;
      let current = spyItems[0];
      for (let i = 0; i < spyItems.length; i++) {
        if (spyItems[i].top <= scrollPos) {
          current = spyItems[i];
        } else {
          break;
        }
      }
      if (current && current.link !== activeLink) {
        if (activeLink) activeLink.classList.remove("active");
        activeLink = current.link;
        activeLink.classList.add("active");

        if (!pointerInsideToc && activeLink.offsetParent !== null) {
          const navRect = tocNav.getBoundingClientRect();
          const linkRect = activeLink.getBoundingClientRect();
          if (linkRect.top < navRect.top + 32 || linkRect.bottom > navRect.bottom - 32) {
            tocNav.scrollTop += linkRect.top - navRect.top - navRect.height * 0.38;
          }
        }
      }
    }

    window.addEventListener(
      "scroll",
      () => {
        if (!spyTicking) {
          spyTicking = true;
          requestAnimationFrame(runScrollSpy);
        }
      },
      { passive: true }
    );
    runScrollSpy();

    if (tocFilter) {
      tocFilter.addEventListener("input", () => {
        const q = tocFilter.value.trim().toLowerCase();
        tocLinks.forEach((link) => {
          const match = !q || link.textContent.toLowerCase().includes(q);
          link.style.display = match ? "" : "none";
        });
      });
    }

    const syncTocTriggerState = () => {
      if (!dockTocBtn) return;
      const open = sidebar.classList.contains("drawer-open");
      dockTocBtn.classList.toggle("is-active", open);
      dockTocBtn.setAttribute("aria-expanded", open ? "true" : "false");
    };

    if (dockTocBtn) {
      dockTocBtn.setAttribute("aria-controls", "doc-sidebar");
      dockTocBtn.setAttribute("aria-expanded", "false");
      dockTocBtn.addEventListener("click", () => {
        const drawer = document.getElementById("site-drawer");
        if (drawer) drawer.classList.remove("open");
        sidebar.classList.toggle("drawer-open");
        syncScrollLock();
        syncTocTriggerState();
        if (sidebar.classList.contains("drawer-open")) {
          const filter = sidebar.querySelector(".toc-filter");
          if (filter && window.matchMedia("(hover: none)").matches) filter.blur();
        }
      });
      // Reflect state changes triggered elsewhere (backdrop tap, Esc, resize).
      const tocStateObserver = new MutationObserver(syncTocTriggerState);
      tocStateObserver.observe(sidebar, { attributes: true, attributeFilter: ["class"] });
      syncTocTriggerState();
    }

    const tocCloseBtn = document.getElementById("toc-drawer-close");
    if (tocCloseBtn) {
      tocCloseBtn.addEventListener("click", () => {
        sidebar.classList.remove("drawer-open");
        syncScrollLock();
        if (dockTocBtn) dockTocBtn.focus();
      });
    }

    // From the chapter drawer, hand over to the full-site navigation drawer so the
    // bottom-right button always leads somewhere.
    const tocOpenNavBtn = document.getElementById("toc-open-nav-btn");
    if (tocOpenNavBtn) {
      tocOpenNavBtn.addEventListener("click", () => {
        sidebar.classList.remove("drawer-open");
        const navDrawer = document.getElementById("site-drawer");
        if (navDrawer) navDrawer.classList.add("open");
        syncScrollLock();
      });
    }
  }

  /* --------------------------------------------------------------------------
     5. Tiers Explorer (tiers.html) — Strictly 从小到大 (#01 -> #97)
     -------------------------------------------------------------------------- */
  function initTiersExplorer() {
    const mount = document.getElementById("tiers-explorer-mount");
    if (!mount || !window.__POWERWIKI_DATA__ || !window.__POWERWIKI_DATA__.tiers) return;

    const { groups, tiers, allCharacters } = window.__POWERWIKI_DATA__;
    const groupMap = {};
    groups.forEach((g) => (groupMap[g.id] = g));
    const charCountByTier = {};
    (allCharacters || []).forEach((c) => {
      if (c && c.tier_slug) {
        charCountByTier[c.tier_slug] = (charCountByTier[c.tier_slug] || 0) + 1;
      }
    });

    const savedPrefs =
      safeGetJSON(storageFor("session"), STORAGE_KEYS.tierPrefs, null) ||
      safeGetJSON(storageFor("local"), STORAGE_KEYS.tierPrefs, {});
    const params = new URLSearchParams(location.search);

    const validSegs = ["all", "terrestrial", "stellar", "transition", "cosmic", "fgh", "beyond", "unranked"];
    const initSeg = params.get("seg") || savedPrefs.segment || "all";

    const state = {
      segment: validSegs.includes(initSeg) ? initSeg : "all",
      view: ["card", "flat", "table"].includes(params.get("view")) ? params.get("view")
        : (["card", "flat", "table"].includes(savedPrefs.view) ? savedPrefs.view : "card"),
      query: params.get("q") !== null ? params.get("q") : (savedPrefs.query || "")
    };

    const segBtns = document.querySelectorAll("[data-tier-seg]");
    const viewBtns = document.querySelectorAll("[data-tier-view]");
    const filterInput = document.getElementById("tier-filter-input");
    const clearBtn = document.getElementById("tier-filter-clear");
    const countBadge = document.getElementById("tier-result-count");

    if (filterInput && state.query) filterInput.value = state.query;

    function persistPrefs() {
      safeSetJSON(storageFor("session"), STORAGE_KEYS.tierPrefs, {
        segment: state.segment,
        view: state.view,
        query: state.query
      });
      safeSetJSON(storageFor("local"), STORAGE_KEYS.tierPrefs, {
        segment: state.segment,
        view: state.view
      });
      // 把筛选状态写回地址栏，方便分享；用 replaceState 不增加历史记录。
      // 其他参数（如 sharecode）原样保留。
      try {
        const u = new URL(location.href);
        u.searchParams.set("view", state.view);
        if (state.segment && state.segment !== "all") u.searchParams.set("seg", state.segment);
        else u.searchParams.delete("seg");
        if (state.query) u.searchParams.set("q", state.query);
        else u.searchParams.delete("q");
        history.replaceState(history.state, "", u.pathname + u.search + u.hash);
      } catch (e) {}
    }

    function matchesTier(t) {
      if (state.segment !== "all" && t.domain !== state.segment) {
        return false;
      }
      if (!state.query) return true;
      const q = state.query.toLowerCase();
      if (/^#\d{1,2}$/.test(q)) return !t.unranked && t.order === Number(q.slice(1));
      const hay = [
        t.code,
        t.name,
        t.family,
        t.energy,
        t.scale,
        t.model,
        t.notes,
        t.code_pinyin,
        t.full_pinyin
      ]
        .join(" ")
        .toLowerCase();
      return q.split(/\s+/).every((tok) => hay.includes(tok));
    }

function renderCard(t) {
      const orderText = t.unranked ? "待定" : `#${String(t.order).padStart(2, "0")}`;
      const cCount = charCountByTier[t.slug] || 0;
      const charPill = cCount > 0 ? `<span class="tier-char-count">${cCount} 角色</span>` : "";
      const artMap = window.PW_TIER_ART_URLS || {};
      const artPath = artMap[t.slug] || `static/img/tiers/${encodeURIComponent(t.group_id || "unranked")}.jpg`;
      const tuneMap = window.PW_TIER_ART_TUNING || {};
      const tuneRaw = typeof tuneMap[t.slug] === "string" ? tuneMap[t.slug] : "";
      const tuneDecl = tuneRaw ? ";" + tuneRaw.replace(/[^A-Za-z0-9%:;.\- ]/g, "") : "";
      const artImg = `<img src="${escapeHTML(resolveUrl(artPath))}" alt="" loading="lazy" decoding="async">`;
      return `
        <a class="tier-card" data-domain="${escapeHTML(t.domain)}" href="${resolveUrl("tier/" + t.slug + ".html")}">
          <span class="tier-card-art" aria-hidden="true" style="${tuneDecl.replace(/^;/, "")}">${artImg}</span>
          <div class="tier-card-top">
            <span class="tier-badge mono">⊙ ${escapeHTML(t.code)}</span>
            <span class="tier-top-right">${charPill}<span class="tier-seq mono">${orderText}</span></span>
          </div>
          <div class="tier-name-row"><h3 class="tier-name">${escapeHTML(t.name)}</h3></div>
          <div class="tier-energy mono">${escapeHTML(t.energy)}</div>
          <p class="tier-scale">${escapeHTML(t.scale)}</p>
        </a>`;
    }

    function renderLadderStream(list) {
      const rows = list
        .map((t) => {
          const orderText = t.unranked ? "—" : `#${String(t.order).padStart(2, "0")}`;
          return `
          <a class="ladder-row" data-domain="${escapeHTML(t.domain)}" href="${resolveUrl("tier/" + t.slug + ".html")}">
            <span class="tier-seq mono">${orderText}</span>
            <span><span class="tier-badge mono">⊙ ${escapeHTML(t.code)}</span></span>
            <span class="ladder-title">${escapeHTML(t.name)}</span>
            <span class="tier-energy mono">${escapeHTML(t.energy)}</span>
            <span class="ladder-scale">${escapeHTML(t.scale)}</span>
            <span class="ladder-arrow">${ICONS.arrowUpRight}</span>
          </a>`;
        })
        .join("");

      return `
        <section class="group-section" id="group-flat">
          <div class="group-header">
            <h2 class="group-title">连续天梯</h2>
            <span class="group-sub">${list.length} 档 · 从小到大</span>
          </div>
          <div class="ladder-list">${rows}</div>
        </section>`;
    }

    function renderTable(list) {
      const rows = list
        .map((t) => {
          const orderText = t.unranked ? "—" : `#${String(t.order).padStart(2, "0")}`;
          return `
          <tr>
            <td class="mono" data-label="序位">${orderText}</td>
            <td data-label="衡天代字"><a href="${resolveUrl("tier/" + t.slug + ".html")}" class="tier-badge mono">⊙ ${escapeHTML(t.code)}</a></td>
            <td data-label="量级名称"><a href="${resolveUrl("tier/" + t.slug + ".html")}" class="table-primary-link">${escapeHTML(t.name)}</a></td>
            <td class="tier-energy mono" data-label="能量 / 数学刻度">${escapeHTML(t.energy)}</td>
            <td data-label="覆盖尺度与典型参照">${escapeHTML(t.scale)}</td>
            <td data-label="计算模型">${escapeHTML(t.model)}</td>
          </tr>`;
        })
        .join("");
      return `
        <div class="data-table-wrap">
          <table class="data-table">
            <thead>
              <tr>
                <th>序位</th>
                <th>衡天代字</th>
                <th>量级名称</th>
                <th>能量 / 数学刻度</th>
                <th>覆盖尺度与典型参照</th>
                <th>计算模型</th>
              </tr>
            </thead>
            <tbody>${rows}</tbody>
          </table>
        </div>`;
    }

    function render() {
      segBtns.forEach((b) => b.classList.toggle("active", b.dataset.tierSeg === state.segment));
      viewBtns.forEach((b) => b.classList.toggle("active", b.dataset.tierView === state.view));
      if (clearBtn) clearBtn.style.display = state.query ? "block" : "none";

      const filtered = tiers.filter(matchesTier);
      if (countBadge) countBadge.textContent = `${filtered.length} / ${tiers.length} 档`;

      if (filtered.length === 0) {
        mount.innerHTML = `
          <div class="empty-state-box">
            <h3 class="empty-state-title">未找到匹配的量级档位</h3>
            <p class="empty-state-sub">请尝试更换检索词或切换上方区间筛选条件。</p>
            <button type="button" class="btn btn-secondary btn-sm" id="reset-tier-filters">重置筛选条件</button>
          </div>`;
        const resetBtn = document.getElementById("reset-tier-filters");
        if (resetBtn) {
          resetBtn.addEventListener("click", () => {
            state.segment = "all";
            state.query = "";
            if (filterInput) filterInput.value = "";
            persistPrefs();
            render();
          });
        }
        return;
      }

      const ranked = filtered.filter((t) => !t.unranked).sort((a, b) => a.order - b.order);
      const unranked = filtered.filter((t) => t.unranked);
      const allOrdered = ranked.concat(unranked);

      if (state.view === "table") {
        mount.innerHTML = renderTable(allOrdered);
        return;
      }

      if (state.view === "flat") {
        mount.innerHTML = renderLadderStream(allOrdered);
        return;
      }

      const orderedGroupIds = [];
      allOrdered.forEach((t) => {
        if (!orderedGroupIds.includes(t.group_id)) orderedGroupIds.push(t.group_id);
      });

      mount.innerHTML = orderedGroupIds
        .map((gid) => {
          const g = groupMap[gid];
          const gItems = allOrdered.filter((t) => t.group_id === gid);
          return `
            <section class="group-section" id="group-${escapeHTML(gid)}">
              <div class="group-header">
                <h2 class="group-title">${escapeHTML(g ? g.title : gid)}</h2>
                <span class="group-sub">${gItems.length} 档</span>
              </div>
              <div class="tier-grid">${gItems.map(renderCard).join("")}</div>
            </section>`;
        })
        .join("");
    }

    segBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        const targetSeg = btn.dataset.tierSeg;
        if (btn.classList.contains("atlas-cell") && state.segment === targetSeg) {
          state.segment = "all";
        } else {
          state.segment = targetSeg;
        }
        persistPrefs();
        render();
      });
    });

    viewBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        state.view = btn.dataset.tierView;
        persistPrefs();
        render();
      });
    });

    if (filterInput) {
      filterInput.addEventListener("input", () => {
        state.query = filterInput.value.trim();
        persistPrefs();
        render();
      });
    }
    if (clearBtn) {
      clearBtn.addEventListener("click", () => {
        state.query = "";
        if (filterInput) filterInput.value = "";
        persistPrefs();
        render();
      });
    }

    render();
  }

  /* --------------------------------------------------------------------------
     6. Characters Explorer (characters.html)
     - Dual Sort: ↑ 按量级从小到大 & A–Z 按首字母排序
     - Clean Cards Navigating to Standalone character/<slug>.html
     -------------------------------------------------------------------------- */
  function initCharactersExplorer() {
    const mount = document.getElementById("chars-explorer-mount");
    if (!mount || !window.__POWERWIKI_DATA__) return;

    const { tiers, allCharacters } = window.__POWERWIKI_DATA__;
    const tierBySlug = {};
    tiers.forEach((t) => (tierBySlug[t.slug] = t));

    const cached =
      safeGetJSON(storageFor("session"), STORAGE_KEYS.charPrefs, null) ||
      safeGetJSON(storageFor("local"), STORAGE_KEYS.charPrefs, {});
    const params = new URLSearchParams(location.search);

    const initSort = params.get("sort") || cached.sort || "asc";
    const validDomains = ["all", "terrestrial", "stellar", "transition", "cosmic", "fgh", "beyond"];
    const initDomain = cached.domain || "all";

    const state = {
      sort: initSort === "alpha" ? "alpha" : "asc",
      series: cached.series || "all",
      domain: validDomains.includes(initDomain) ? initDomain : "all",
      query: params.get("q") !== null ? params.get("q") : (cached.query || "")
    };

    const sortBtns = document.querySelectorAll("[data-char-sort]");
    const domainBtns = document.querySelectorAll("[data-char-domain]");
    const seriesSelect = document.getElementById("char-series-select");
    const filterInput = document.getElementById("char-filter-input");
    const alphaBar = document.getElementById("char-alpha-bar");
    const alphaLettersEl = document.getElementById("char-alpha-letters");
    const countBadge = document.getElementById("char-result-count");

    if (filterInput && state.query) filterInput.value = state.query;

    function persistPrefs() {
      safeSetJSON(storageFor("session"), STORAGE_KEYS.charPrefs, {
        sort: state.sort,
        series: state.series,
        domain: state.domain,
        query: state.query
      });
      safeSetJSON(storageFor("local"), STORAGE_KEYS.charPrefs, { sort: state.sort });
    }

    const pool = (allCharacters || []).map((c) => {
      const tier = tierBySlug[c.tier_slug] || tierBySlug["pending"];
      return Object.assign({}, c, {
        _tier: tier,
        _order: tier ? tier.order : 999,
        _domain: tier ? tier.domain : "unranked"
      });
    });

    const compactRoster = pool.length <= 8;
    if (compactRoster) {
      state.domain = "all";
      state.series = "all";
    }

    if (seriesSelect) {
      const allSeries = Array.from(new Set(pool.map((c) => c.series).filter(Boolean))).sort();
      seriesSelect.innerHTML =
        `<option value="all">全部作品（${allSeries.length}）</option>` +
        allSeries.map((s) => `<option value="${escapeHTML(s)}">${escapeHTML(s)}</option>`).join("");
      if (allSeries.includes(state.series)) {
        seriesSelect.value = state.series;
      } else {
        state.series = "all";
      }
    }

    function renderCharCard(c) {
      const t = c._tier;
      const orderLabel = t && !t.unranked ? `#${String(t.order).padStart(2, "0")}` : "待定";
      const originLine = escapeHTML(c.series || "未知出处");
      const tierLine = `<div class="char-tier-line"><span>${escapeHTML(t ? t.name : "待定")}</span><span class="mono">${orderLabel}</span></div>`;
      const summary = `<p class="char-summary">${escapeHTML(c.card_summary || c.summary || "")}</p>`;
      const foot = `<div class="char-foot"><span>${escapeHTML(c.doc_date || "已归档")} 更新</span><span class="card-link-hint">阅读档案 ${ICONS.arrowUpRight}</span></div>`;

      if (c.image_url) {
        const rawShape = c.image_shape || "portrait";
        const shape = ["landscape", "square", "portrait"].includes(rawShape) ? rawShape : "portrait";
        const cardUrl = c.image_url.replace(/[^/]+$/, "card-800.webp");
        const imageUrl = resolveUrl(cardUrl);
        const sizeAttrs = ' width="800" height="450"';
        return `
        <a class="char-card has-media media-top char-card-${escapeHTML(c.slug)}" href="${resolveUrl("character/" + c.slug + ".html")}">
          <div class="char-card-media is-${shape}" data-art-label="${escapeHTML((c.pinyin || c.slug).toUpperCase())}"><span class="char-card-ambience" aria-hidden="true" style="background-image:url('${escapeHTML(imageUrl)}')"></span><img class="char-card-img" src="${escapeHTML(imageUrl)}" alt="${escapeHTML(c.name)}"${sizeAttrs} loading="lazy"></div>
          <div class="char-card-body">
            <div class="char-head">
              <div class="char-meta"><h3 class="char-name">${escapeHTML(c.name)}</h3><div class="char-origin">${originLine}</div></div>
              <span class="tier-badge gold mono">⊙ ${escapeHTML(t ? t.code : "待定")}</span>
            </div>
            ${tierLine}${summary}${foot}
          </div>
        </a>`;
      }

      return `
        <a class="char-card" href="${resolveUrl("character/" + c.slug + ".html")}">
          <div class="char-head">
            <div class="char-identity"><div class="char-monogram">${escapeHTML(c.name.slice(0, 1))}</div><div class="char-meta"><h3 class="char-name">${escapeHTML(c.name)}</h3><div class="char-origin">${originLine}</div></div></div>
            <span class="tier-badge gold mono">⊙ ${escapeHTML(t ? t.code : "待定")}</span>
          </div>
          ${tierLine}${summary}${foot}
        </a>`;
    }

    function render() {
      sortBtns.forEach((b) => b.classList.toggle("active", b.dataset.charSort === state.sort));
      domainBtns.forEach((b) => b.classList.toggle("active", b.dataset.charDomain === state.domain));

      const filtered = pool.filter((c) => {
        if (state.series !== "all" && c.series !== state.series) return false;
        if (state.domain !== "all" && c._domain !== state.domain) return false;
        if (!state.query) return true;
        const q = state.query.toLowerCase();
        const hay = [
          c.name,
          c.pinyin,
          c.initial,
          c.alias,
          c.series,
          c.realm,
          c.summary,
          c.full_writing || "",
          c._tier ? c._tier.code : "",
          c._tier ? c._tier.name : "",
          JSON.stringify(c.dims || {})
        ]
          .join(" ")
          .toLowerCase();
        return q.split(/\s+/).every((tok) => hay.includes(tok));
      });

      if (countBadge) {
        countBadge.textContent = `${filtered.length} / ${pool.length} 位`;
      }

      if (pool.length === 0) {
        if (alphaBar) alphaBar.classList.remove("visible");
        mount.innerHTML = `
          <div class="empty-state-box">
            <h3 class="empty-state-title">当前暂未收录角色档案</h3>
            <p class="empty-state-sub">角色库已清空待录。后续在 data/characters.json 中录入角色后，将自动生成专属独立页面并支持按量级从小到大与按首字母 A–Z 排序。</p>
          </div>`;
        return;
      }

      if (filtered.length === 0) {
        if (alphaBar) alphaBar.classList.remove("visible");
        mount.innerHTML = `
          <div class="empty-state-box">
            <h3 class="empty-state-title">没有符合筛选条件的角色</h3>
            <p class="empty-state-sub">当前区间或检索词下暂无匹配角色，可重置筛选查看全部角色。</p>
            <button type="button" class="btn btn-secondary btn-sm" id="reset-char-filters">重置筛选条件</button>
          </div>`;
        const resetBtn = document.getElementById("reset-char-filters");
        if (resetBtn) {
          resetBtn.addEventListener("click", () => {
            state.domain = "all";
            state.series = "all";
            state.query = "";
            if (filterInput) filterInput.value = "";
            if (seriesSelect) seriesSelect.value = "all";
            persistPrefs();
            render();
          });
        }
        return;
      }

      if (compactRoster) {
        if (alphaBar) alphaBar.classList.remove("visible");
        const sorted = filtered.slice().sort((a, b) => {
          if (state.sort === "alpha") return String(a.pinyin || a.name).localeCompare(String(b.pinyin || b.name));
          const diff = a._order - b._order;
          return diff !== 0 ? diff : String(a.pinyin || a.name).localeCompare(String(b.pinyin || b.name));
        });
        mount.innerHTML = `<div class="char-grid compact-roster-grid">${sorted.map(renderCharCard).join("")}</div>`;
        return;
      }

      if (state.sort === "alpha") {
        if (alphaBar) alphaBar.classList.add("visible");
        const buckets = {};
        filtered.forEach((c) => {
          const L = (c.initial || "#").toUpperCase();
          if (!buckets[L]) buckets[L] = [];
          buckets[L].push(c);
        });
        const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("");
        if (alphaLettersEl) {
          alphaLettersEl.innerHTML = alphabet
            .map((L) => {
              const has = buckets[L] && buckets[L].length > 0;
              return `<button type="button" class="alpha-key mono ${has ? "" : "disabled"}" ${
                has ? `data-char-letter="${L}" title="定位至首字母 ${L}"` : "disabled"
              }>${L}</button>`;
            })
            .join("");
          alphaLettersEl.querySelectorAll("[data-char-letter]").forEach((btn) => {
            btn.addEventListener("click", () => {
              const el = document.getElementById("char-letter-" + btn.dataset.charLetter);
              if (el) scrollToElementWithOffset(el, true);
            });
          });
        }

        mount.innerHTML = Object.keys(buckets)
          .sort()
          .map((L) => {
            const list = buckets[L]
              .slice()
              .sort((a, b) => String(a.pinyin || a.name).localeCompare(String(b.pinyin || b.name)));
            return `
              <section class="group-section" id="char-letter-${escapeHTML(L)}">
                <div class="group-header">
                  <h2 class="group-title"><span class="letter-pill">${escapeHTML(L)}</span> 首字母 ${escapeHTML(L)}</h2>
                  <span class="group-sub">${list.length} 位角色</span>
                </div>
                <div class="char-grid">${list.map(renderCharCard).join("")}</div>
              </section>`;
          })
          .join("");
      } else {
        if (alphaBar) alphaBar.classList.remove("visible");
        const sorted = filtered.slice().sort((a, b) => {
          const diff = a._order - b._order;
          return diff !== 0 ? diff : String(a.pinyin || a.name).localeCompare(String(b.pinyin || b.name));
        });
        mount.innerHTML = `
          <section class="group-section" id="char-scale-list">
            <div class="group-header">
              <h2 class="group-title">按主档量级从小到大排列（低量级 → 高量级）</h2>
              <span class="group-sub">${sorted.length} 位角色</span>
            </div>
            <div class="char-grid">${sorted.map(renderCharCard).join("")}</div>
          </section>`;
      }
    }

    sortBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        state.sort = btn.dataset.charSort;
        persistPrefs();
        render();
      });
    });

    domainBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        state.domain = btn.dataset.charDomain;
        persistPrefs();
        render();
      });
    });

    if (seriesSelect) {
      seriesSelect.addEventListener("change", () => {
        state.series = seriesSelect.value;
        persistPrefs();
        render();
      });
    }

    if (filterInput) {
      filterInput.addEventListener("input", () => {
        state.query = filterInput.value.trim();
        persistPrefs();
        render();
      });
    }

    render();
  }

  /* --------------------------------------------------------------------------
     7. Global Search Modal (Ctrl+K) & Dedicated Search Page
     -------------------------------------------------------------------------- */
  /* 索引包（约 400 KB）在非探索器页面里改为按需加载：
     第一次打开检索时才注入 <script>，加载完再渲染结果，功能完全一致。 */
  let indexLoadPromise = null;
  function ensureSearchData() {
    if (window.__POWERWIKI_INDEX__) return Promise.resolve();
    if (indexLoadPromise) return indexLoadPromise;
    const src = window.__PW_INDEX_SRC__;
    if (!src) return Promise.resolve();
    indexLoadPromise = new Promise((resolve, reject) => {
      const tag = document.createElement("script");
      tag.src = src;
      tag.async = true;
      tag.onload = resolve;
      tag.onerror = () => {
        tag.remove();
        indexLoadPromise = null;          // 下次打开检索时重新加载
        reject(new Error("索引未载入"));
      };
      document.head.appendChild(tag);
    });
    return indexLoadPromise;
  }

  function runSearchQuery(rawQuery, typeFilter) {
    const index = window.__POWERWIKI_INDEX__ || [];
    const q = (rawQuery || "").trim().toLowerCase();
    const tokens = q ? q.split(/\s+/).filter(Boolean) : [];

    const results = [];
    for (const item of index) {
      if (typeFilter && typeFilter !== "all" && item.type !== typeFilter) continue;
      if (tokens.length === 0) {
        results.push({ item, score: item.type === "char" ? 55 : item.type === "tier" ? 50 : 30 });
        continue;
      }
      const titleLow = (item.title || "").toLowerCase();
      const codeLow = (item.code || "").toLowerCase();
      const bodyLow = (item.text || "").toLowerCase();
      const pyLow = (item.pinyin || "").toLowerCase();

      let allMatched = true;
      let score = 0;
      for (const tok of tokens) {
        const inCode = codeLow === tok || codeLow.includes(tok);
        const inTitle = titleLow.includes(tok);
        const inPy = pyLow.includes(tok);
        const inBody = bodyLow.includes(tok);
        if (!inCode && !inTitle && !inPy && !inBody) {
          allMatched = false;
          break;
        }
        if (codeLow === tok) score += 120;
        else if (inCode) score += 70;
        if (titleLow === tok) score += 100;
        else if (inTitle) score += 50;
        if (inPy) score += 35;
        if (inBody) score += 15;
      }
      if (allMatched) results.push({ item, score });
    }

    results.sort((a, b) => b.score - a.score);
    return results.map((r) => r.item);
  }

  function highlightSnippet(text, rawQuery) {
    const clean = String(text || "");
    const tokens = (rawQuery || "")
      .trim()
      .split(/\s+/)
      .filter((t) => t.length >= 1);
    if (tokens.length === 0) {
      return escapeHTML(clean.slice(0, 145)) + (clean.length > 145 ? "…" : "");
    }
    const lower = clean.toLowerCase();
    let firstIdx = -1;
    for (const tok of tokens) {
      const idx = lower.indexOf(tok.toLowerCase());
      if (idx !== -1 && (firstIdx === -1 || idx < firstIdx)) firstIdx = idx;
    }
    const start = Math.max(0, firstIdx - 32);
    const slice =
      (start > 0 ? "…" : "") +
      clean.slice(start, start + 150) +
      (start + 150 < clean.length ? "…" : "");
    let html = escapeHTML(slice);
    tokens.forEach((tok) => {
      const safeTok = escapeHTML(tok).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      if (safeTok) {
        html = html.replace(new RegExp("(" + safeTok + ")", "gi"), "<mark>$1</mark>");
      }
    });
    return html;
  }

  const TYPE_LABELS = {
    tier: "量级天梯",
    char: "角色档案",
    rules: "衡天第六版",
    materials: "材质能量库"
  };

  function initGlobalSearchModal() {
    const triggers = document.querySelectorAll("#global-search-trigger, .js-open-search");
    const backdrop = document.getElementById("search-modal");
    const input = document.getElementById("search-modal-input");
    const closeBtn = document.getElementById("search-modal-close");
    const body = document.getElementById("search-modal-results");
    const tabBtns = document.querySelectorAll("[data-search-tab]");

    if (!backdrop || !input || !body) return;
    let activeTab = "all";
    let focusedIdx = 0;
    let lastFocus = null;

    function closeModal() {
      backdrop.classList.remove("open");
      syncScrollLock();
      if (lastFocus && lastFocus !== document.body && lastFocus.focus) lastFocus.focus();
    }

    function renderHits() {
      if (!window.__POWERWIKI_INDEX__) return;   // 索引未到时不要显示"未找到"
      const q = input.value;
      const hits = runSearchQuery(q, activeTab).slice(0, 30);
      focusedIdx = 0;
      if (hits.length === 0) {
        body.innerHTML = `<div class="search-modal-empty">未找到与「${escapeHTML(q)}」相关的条目，可尝试检索「宇◆」「归因」「完整书写」「中子星」「花岗岩」。</div>`;
        return;
      }
      body.innerHTML = hits
        .map(
          (h, idx) => `
          <a class="search-hit ${idx === 0 ? "focused" : ""}" href="${resolveUrl(h.url)}">
            <div class="search-hit-top">
              <span class="search-hit-title">${highlightSnippet(h.title, q)}</span>
              <span class="search-hit-type">${escapeHTML(h.badge || TYPE_LABELS[h.type] || h.type)}</span>
            </div>
            <div class="search-hit-snippet">${highlightSnippet(h.text, q)}</div>
          </a>`
        )
        .join("");

      body.querySelectorAll(".search-hit").forEach((el) => {
        el.addEventListener("click", closeModal);
      });
    }

    function openModal() {
      lastFocus = document.activeElement;
      const drawer = document.getElementById("site-drawer");
      if (drawer) drawer.classList.remove("open");
      const sidebar = document.getElementById("doc-sidebar");
      if (sidebar) sidebar.classList.remove("drawer-open");
      backdrop.classList.add("open");
      syncScrollLock();
      setTimeout(() => input.focus(), 25);
      /* 索引还没到就先给个占位，加载完再渲染，弹窗本身不等待 */
      if (!window.__POWERWIKI_INDEX__) {
        body.innerHTML = '<div class="search-modal-empty">正在载入索引…</div>';
        ensureSearchData().then(renderHits).catch(() => {
          body.innerHTML = '<div class="search-modal-empty">检索索引没有载入，请检查网络后重新打开检索。</div>';
        });
      } else {
        renderHits();
      }
    }

    triggers.forEach((t) => t.addEventListener("click", openModal));
    if (closeBtn) closeBtn.addEventListener("click", closeModal);
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) closeModal();
    });

    tabBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        activeTab = btn.dataset.searchTab;
        tabBtns.forEach((b) => b.classList.toggle("active", b === btn));
        renderHits();
      });
    });

    input.addEventListener("input", renderHits);
    input.addEventListener("keydown", (e) => {
      const items = Array.from(body.querySelectorAll(".search-hit"));
      if (!items.length) return;
      if (e.key === "ArrowDown") {
        e.preventDefault();
        focusedIdx = (focusedIdx + 1) % items.length;
        items.forEach((el, i) => el.classList.toggle("focused", i === focusedIdx));
        items[focusedIdx].scrollIntoView({ block: "nearest" });
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        focusedIdx = (focusedIdx - 1 + items.length) % items.length;
        items.forEach((el, i) => el.classList.toggle("focused", i === focusedIdx));
        items[focusedIdx].scrollIntoView({ block: "nearest" });
      } else if (e.key === "Enter" && items[focusedIdx]) {
        e.preventDefault();
        items[focusedIdx].click();
      }
    });

    document.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        openModal();
      } else if (
        e.key === "/" &&
        !["INPUT", "TEXTAREA", "SELECT"].includes((document.activeElement || {}).tagName)
      ) {
        e.preventDefault();
        openModal();
      } else if (e.key === "Escape") {
        const wasOpen = backdrop.classList.contains("open");
        closeAllDrawersAndModals();
        if (wasOpen && lastFocus && lastFocus !== document.body && lastFocus.focus) lastFocus.focus();
      }
    });
  }

  function initDedicatedSearchPage() {
    const mount = document.getElementById("dedicated-search-results");
    const input = document.getElementById("dedicated-search-input");
    const typeBtns = document.querySelectorAll("[data-page-search-type]");
    if (!mount || !input) return;

    const params = new URLSearchParams(location.search);
    let curType = params.get("type") || "all";
    if (params.get("q")) input.value = params.get("q");

    function render() {
      typeBtns.forEach((b) => b.classList.toggle("active", b.dataset.pageSearchType === curType));
      const q = input.value;
      const all = runSearchQuery(q, curType);
      const hits = all.slice(0, 60);
      const countEl = document.getElementById("dedicated-search-count");
      if (countEl) countEl.textContent = all.length > hits.length
        ? `共 ${all.length} 条，显示前 ${hits.length} 条`
        : `${all.length} 条结果`;

      if (hits.length === 0) {
        mount.innerHTML = `
          <div class="empty-state-box">
            <h3 class="empty-state-title">没有找到匹配内容</h3>
            <p class="empty-state-sub">试试检索代字（如 恒○、宇◆、外·门）、第六版规则（如 明确设定陈述、标注图与动图、归因审查）或材质名称（如 中子星、花岗岩）。</p>
          </div>`;
        return;
      }

      mount.innerHTML = hits
        .map(
          (h) => `
          <a class="search-hit card-mode" href="${resolveUrl(h.url)}">
            <div class="search-hit-top">
              <span class="search-hit-title">${highlightSnippet(h.title, q)}</span>
              <span class="search-hit-type">${escapeHTML(h.badge || TYPE_LABELS[h.type] || h.type)}</span>
            </div>
            <div class="search-hit-snippet">${highlightSnippet(h.text, q)}</div>
          </a>`
        )
        .join("");
    }

    input.addEventListener("input", render);
    typeBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        curType = btn.dataset.pageSearchType;
        render();
      });
    });

    document.querySelectorAll("[data-hot-query]").forEach((chip) => {
      chip.addEventListener("click", () => {
        input.value = chip.getAttribute("data-hot-query");
        render();
      });
    });

    render();
  }

  function initReadingProgress() {
    const bar = document.getElementById("reading-progress-bar");
    const article = document.querySelector(".markdown-body");
    if (!bar || !article) return;

    let queued = false;
    function update() {
      queued = false;
      const headerHeight = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--header-h")) || 64;
      const articleTop = article.getBoundingClientRect().top + window.scrollY;
      const start = articleTop - headerHeight - 24;
      const end = articleTop + article.offsetHeight - window.innerHeight * 0.55;
      const progress = Math.min(1, Math.max(0, (window.scrollY - start) / Math.max(1, end - start)));
      bar.style.transform = `scaleX(${progress})`;
      bar.parentElement.classList.toggle("is-reading", progress > 0 && progress < 1);
      bar.parentElement.classList.toggle("is-complete", progress >= 1);
    }
    function requestUpdate() {
      if (queued) return;
      queued = true;
      requestAnimationFrame(update);
    }

    window.addEventListener("scroll", requestUpdate, { passive: true });
    window.addEventListener("resize", requestUpdate);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(requestUpdate);
    update();
  }

  function initHorizontalRails() {
    document.querySelectorAll(".chip-rail, .alpha-letters").forEach((rail) => {
      rail.addEventListener(
        "wheel",
        (e) => {
          if (rail.scrollWidth > rail.clientWidth && Math.abs(e.deltaY) > Math.abs(e.deltaX)) {
            e.preventDefault();
            rail.scrollLeft += e.deltaY;
          }
        },
        { passive: false }
      );
    });
  }

  /* --------------------------------------------------------------------------
     Figure Lightbox — 点插图留在当前页放大，不跳新页面 / 新标签
     主屏幕启动（standalone）时没有返回键，target="_blank" 会让用户滑回 App；
     网页版则直接开新标签页。这里用事件委托接管，页面 HTML 保持原样。
     保留 Ctrl/Cmd/Shift/Alt + 点击与中键，需要新标签时仍可自行打开。
     -------------------------------------------------------------------------- */
  function initFigureLightbox() {
    if (!document.querySelector("a.md-figure-link[href]")) return;

    const box = document.createElement("div");
    box.className = "pw-figure-lightbox";
    box.hidden = true;
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-modal", "true");
    box.setAttribute("aria-label", "图片放大查看");
    box.innerHTML =
      '<button class="pw-figure-close" type="button" aria-label="关闭图片查看">&times;</button>' +
      '<div class="pw-figure-stage"><img class="pw-figure-img" alt="" decoding="async"></div>';
    document.body.appendChild(box);

    const stage = box.querySelector(".pw-figure-stage");
    const img = box.querySelector(".pw-figure-img");
    const closeBtn = box.querySelector(".pw-figure-close");
    let trigger = null;

    function close() {
      if (box.hidden) return;
      box.classList.remove("is-open");
      box.hidden = true;
      document.body.classList.remove("pw-figure-open");
      img.removeAttribute("src");
      img.alt = "";
      if (trigger && trigger.isConnected) trigger.focus();
      trigger = null;
    }

    function open(link) {
      const href = link.getAttribute("href");
      if (!href) return;
      trigger = link;
      const thumb = link.querySelector("img");
      img.alt = thumb ? thumb.getAttribute("alt") || "" : "";
      img.src = href;
      stage.scrollTop = 0;
      box.hidden = false;
      // 强制一次布局，让入场过渡真正跑起来
      void box.offsetWidth;
      box.classList.add("is-open");
      document.body.classList.add("pw-figure-open");
      closeBtn.focus();
    }

    document.addEventListener("click", (e) => {
      if (e.defaultPrevented || e.button !== 0) return;
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const link = e.target.closest && e.target.closest("a.md-figure-link[href]");
      if (!link) return;
      e.preventDefault();
      open(link);
    });

    // 点图片本身不关闭，点空白处或按钮才关闭
    box.addEventListener("click", (e) => {
      if (e.target === box || e.target === stage || e.target === closeBtn) close();
    });

    // 焦点留在对话框内：只有一个可聚焦控件
    box.addEventListener("keydown", (e) => {
      if (e.key === "Tab") {
        e.preventDefault();
        closeBtn.focus();
      }
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !box.hidden) {
        e.preventDefault();
        close();
      }
    });
  }

  /* --------------------------------------------------------------------------
     Boot — Render synchronous DOM lists FIRST, then restore cached scrollY
     -------------------------------------------------------------------------- */
  function bootAll() {
    initMobileNav();
    initTiersExplorer();
    initCharactersExplorer();
    initDedicatedSearchPage();
    initDocumentReader();
    initReadingProgress();
    initBrowsingCacheAndBack();
    initGlobalSearchModal();
    initHorizontalRails();
    initFigureLightbox();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootAll);
  } else {
    bootAll();
  }
})();
