// version and paths are emitted from the public build, never from requests.
const prefix = "haazy-shell-";
const name = prefix + version;
self.addEventListener("install", event => {
  event.waitUntil((async () => {
    const cache = await caches.open(name);
    await cache.addAll(paths.map(path => new Request(path, {
      credentials: "omit", cache: "reload", redirect: "error",
    })));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", event => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) {
      if (key.startsWith(prefix) && key !== name) await caches.delete(key);
    }
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin ||
      request.headers.has("authorization") || request.headers.has("range")) return;
  const navigation = request.mode === "navigate" &&
    /^\/(?:index\.html|login|chats(?:\/\d+)?)?$/.test(url.pathname);
  const asset = !url.search && paths.includes(url.pathname) &&
    ["script", "style", "image"].includes(request.destination);
  if (!navigation && !asset) return;
  // Never write a runtime response, even for a document with a query.
  event.respondWith((async () => {
    const cache = await caches.open(name);
    if (asset) return (await cache.match(url.pathname)) || fetch(request);
    try {
      return await fetch(request);
    } catch {
      return (await cache.match("/index.html")) || Response.error();
    }
  })());
});
