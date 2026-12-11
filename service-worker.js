/* ==========================================================================
   衡天⊙ PowerWiki — 离线缓存
   目标：断网也能打开已看过的页面，并且打开就有壳，不用等网络。全站无安装提示。
   策略：
     - 页面导航：先走网络，失败回缓存，再失败回 offline.html（永不白屏）
     - 样式 / 脚本 / manifest：先走网络（保证改完立刻生效），断网回缓存
     - 字体 / 图片：缓存优先 + 后台更新（这些文件基本不变，省流量）
     - 站内资源随看随缓存，离线时可用的页面会越来越多
   注意：service worker 只在 https 或 localhost 下注册，本地 file:// 打开不受影响。
   ========================================================================== */
const VERSION = "pw-v120";
const SHELL_CACHE = `${VERSION}-shell`;
const RUNTIME_CACHE = `${VERSION}-runtime`;

// 站点全站靠 URL 上的 sharecode 作访问凭据；网关对「不带码」的请求会返回
// 「链接不完整」错误页（HTML 200），不是真实静态资源。SW 自己的预缓存 /
// warmShell / 后台补种请求都是相对路径、不带码，历史上会把错误页缓存进
// shell/runtime，导致主屏幕图标偶发拿到旧内容或错误页。页面加载后通过
// postMessage 把当前 sharecode 告诉 SW，这里保存下来，供所有内部请求补齐。
let SHARE = "";
function withShare(url) {
  const u = new URL(url, self.registration.scope);
  if (SHARE && !u.searchParams.has("sharecode")) {
    u.searchParams.set("sharecode", SHARE);
  }
  return u.href;
}
// 只缓存「看起来是真资源」的成功响应：网关的错误页是 text/html 200，
// 若被当作 css/js 缓存会污染离线层。
function isRealAsset(res, url, body) {
  if (!res || !res.ok) return false;
  const ct = (res.headers.get("content-type") || "").toLowerCase();
  // 网关的「链接不完整」页是 text/html，别把它当 css/js/manifest 缓存。
  if (/\.css$/i.test(url.pathname)) return ct.includes("css") || ct.includes("javascript");
  if (/\.(js|mjs)$/i.test(url.pathname)) return ct.includes("javascript") || ct.includes("text/plain") || ct.includes("application/octet-stream");
  if (/\.webmanifest$/i.test(url.pathname)) return ct.includes("json") || ct.includes("manifest");
  // HTML 页面：错误页正文含特定标题，读一小段正文甄别（仅在传入 body 时）。
  if (ct.includes("html") && body) {
    if (/链接不完整|link incomplete/i.test(body.slice(0, 2048))) return false;
  }
  return true;
}

const SHELL = [
  "./",
  "./index.html",
  "./offline.html",
  "./manifest.webmanifest",
  "./rules.html",
  "./tiers.html",
  "./characters.html",
  "./materials.html",
  "./static/css/style.css",
  "./static/css/editorial.css",
  "./static/css/experience.css",
  "./static/css/editions.css",
  "./static/css/clearbar.css",
  "./static/css/polish.css",
  "./static/css/app.css",
  "./static/js/theme.js",
  "./static/js/app.js",
  "./static/js/pwa.js",
  "./static/js/chrome.js",
  "./static/js/editions.js",
  "./static/js/browse-memory.js",
  "./static/img/icons/icon-192.png",
  "./static/img/icons/icon-512.png",
  "./static/img/icons/apple-touch-icon.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    (async () => {
      const cache = await caches.open(SHELL_CACHE);
      // 单个文件失败不该让整次安装失败（比如某个页面刚好被改名）
      await Promise.all(
        SHELL.map(async (url) => {
          // install 时 SHARE 往往还为空，HTML 页面不带码会拿到「链接不完整」；
          // 因此这里只缓存非 HTML 资源，HTML 交给收到 sharecode 后的 warmShell。
          if (/\.html$/i.test(url) || url === "./") return;
          try {
            const res = await fetch(withShare(url), { cache: "reload" });
            if (isRealAsset(res, new URL(url, self.registration.scope))) {
              await cache.put(withShare(url), res.clone());
            }
          } catch (err) { /* 单个失败不该让整次安装失败 */ }
        })
      );
      self.skipWaiting();
    })()
  );
});

async function warmShell() {
  const cache = await caches.open(SHELL_CACHE);
  await Promise.all(
    SHELL.map(async (url) => {
      const abs = new URL(url, self.registration.scope);
      try {
        const href = withShare(url);
        // 始终带码重新拉取并覆盖：这样能把 install 阶段（SHARE 还为空时）
        // 可能误缓存的错误页纠正成真实内容。
        const res = await fetch(href, { cache: "reload" });
        if (!isRealAsset(res, abs)) return;
        // 清掉同 path 的旧键（带码/不带码），避免错误页残留被误命中。
        const old = (await cache.keys()).filter((k) => new URL(k.url).pathname === abs.pathname);
        await Promise.all(old.map((k) => cache.delete(k)));
        await cache.put(href, res.clone());
      } catch (err) {
        /* 断网时补不齐很正常，下次再补 */
      }
    })
  );
}

self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      const keys = await caches.keys();
      await Promise.all(
        keys.filter((k) => !k.startsWith(VERSION)).map((k) => caches.delete(k))
      );
      await self.clients.claim();
      // 缓存被系统回收、或者用户手动清过，这里补齐常用的几个页面
      await warmShell();
    })()
  );
});

function isStatic(url) {
  return /\.(?:css|js|mjs|woff2?|ttf|otf|png|jpe?g|webp|avif|gif|svg|ico|json|webmanifest)$/i.test(
    url.pathname
  );
}

function isCode(url) {
  return /\.(?:css|js|mjs|webmanifest)$/i.test(url.pathname);
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return; // 跨域一律不管

  // 页面导航：网络优先，断网回落缓存，再回落离线页
  if (req.mode === "navigate") {
    event.respondWith(
      (async () => {
        try {
          const fresh = await fetch(req);
          // 只缓存真正存在的页面：404 之类的错误页不要留在本地
          if (fresh && fresh.ok) {
            const cache = await caches.open(RUNTIME_CACHE);
            cache.put(req, fresh.clone());
          }
          return fresh;
        } catch (err) {
          const cached = (await caches.match(req)) || (await caches.match(req, { ignoreSearch: true }));
          if (cached) return cached;
          const offline =
            (await caches.match(new URL("./offline.html", self.registration.scope).href)) ||
            (await caches.match("./offline.html"));
          if (offline) return offline;
          return new Response("离线，且这个页面还没缓存过。", {
            status: 503,
            headers: { "Content-Type": "text/plain; charset=utf-8" },
          });
        }
      })()
    );
    return;
  }

  if (!isStatic(url)) return;

  // 代码类资源更新频繁：先走网络，成功就顺手更新缓存；失败（离线）才用缓存。
  // 反过来（缓存优先）会让改完的样式在用户那里「晚一天」才生效。
  if (isCode(url)) {
    event.respondWith(
      (async () => {
        try {
          const fresh = await fetch(req);
          if (isRealAsset(fresh, url)) {
            const cache = await caches.open(RUNTIME_CACHE);
            cache.put(req, fresh.clone());
          }
          return fresh;
        } catch (err) {
          const cached = await caches.match(req);
          return cached || new Response("", { status: 504, statusText: "offline" });
        }
      })()
    );
    return;
  }

  // 字体 / 图片：缓存优先 + 后台更新
  event.respondWith(
    (async () => {
      const cached = await caches.match(req, { ignoreSearch: false });
      const network = fetch(req)
        .then(async (res) => {
          if (isRealAsset(res, url)) {
            const cache = await caches.open(RUNTIME_CACHE);
            cache.put(req, res.clone());
          }
          return res;
        })
        .catch(() => null);
      if (cached) return cached;
      const fresh = await network;
      return (
        fresh ||
        new Response("", { status: 504, statusText: "offline" })
      );
    })()
  );
});

// 页面里可以让 SW 预热当前栏目，方便「今天看过的明天没网也能看」
self.addEventListener("message", (event) => {
  const data = event.data || {};
  // 页面把当前 sharecode 告诉 SW：所有内部请求（预缓存 / warmShell / 补种）
  // 都靠它补齐凭据，否则网关会返回「链接不完整」错误页污染缓存。
  if (data.type === "pw-share" && typeof data.sharecode === "string") {
    const changed = data.sharecode !== SHARE;
    SHARE = data.sharecode;
    if (changed) event.waitUntil(warmShell()); // 拿到正确凭据后重预热
    return;
  }
  if (data.type === "pw-warm-shell") {
    event.waitUntil(warmShell());
    return;
  }
  if (data.type === "pw-precache" && Array.isArray(data.urls)) {
    event.waitUntil(
      (async () => {
        const cache = await caches.open(RUNTIME_CACHE);
        await Promise.all(
          data.urls.slice(0, 40).map(async (u) => {
            try {
              const href = withShare(u);
              const res = await fetch(href, { cache: "reload" });
              if (isRealAsset(res, new URL(u, self.registration.scope))) {
                await cache.put(href, res.clone());
              }
            } catch (err) { /* 单条失败不影响其它 */ }
          })
        );
      })()
    );
  }
});
