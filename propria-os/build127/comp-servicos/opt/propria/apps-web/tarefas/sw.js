const CACHE_NAME = "shougakkou-af23c97839";
const ASSETS = [
  "./",
  "./index.html",
  "./styles.css",
  "./app.js",
  "./manifest.json",
  "./icon.svg",
  "./icon-192.png",
  "./icon-512.png",
  "./icon-maskable-512.png",
  "./mario-world.html",
  "./three.module.min.js"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(ASSETS);
    }).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))
      );
    }).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  // Para requisições da API local (TTS / IA), não interceptar
  if (event.request.url.includes(":9000") || event.request.url.includes("/api/")) {
    return;
  }
  // Estratégia Network-First: tenta a rede (pega atualizações na hora); se
  // falhar (offline), cai no cache; se nem isso existir, serve o app shell
  // para navegações em vez de estourar um TypeError com respondWith(undefined).
  // Modelo de voz (Hugging Face) e wasm (/ort/) são pesados e têm cache próprio: não passam pelo SW.
  if (new URL(event.request.url).origin !== self.location.origin || event.request.url.includes("/ort/")) return;
  event.respondWith(
    fetch(event.request)
      .then((response) => {
        if (response && response.status === 200) {
          const copy = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, copy));
        }
        return response;
      })
      .catch(async () => {
        const cached = await caches.match(event.request, { ignoreSearch: true });
        if (cached) return cached;
        if (event.request.mode === "navigate") return caches.match("./index.html");
        return Response.error();
      })
  );
});
