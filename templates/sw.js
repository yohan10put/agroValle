{% load static %}// Service worker de AgroValle.
// - CSS y JS: primero red (así nunca se mezcla una página nueva con estilos viejos);
//   sin señal, la copia guardada. Imágenes y demás estáticos: primero caché.
// - Páginas: primero red; sin señal, la última copia guardada. app.js además
//   pre-carga el calendario completo del productor en la caché de páginas.
// - Notificaciones push.
// Los registros hechos sin señal los guarda y envía app.js (IndexedDB).
const ESTATICOS = "agrovalle-static-v49";
const PAGINAS = "agrovalle-paginas";
const ARCHIVOS = [
  "{% static 'css/app.css' %}?v=20261208c",
  "{% static 'js/app.js' %}",
  "{% static 'js/htmx.min.js' %}",
  "{% static 'img/icono.svg' %}",
  "{% static 'img/icono-192.png' %}",
];

const SIN_CONEXION = `<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Sin conexión</title>
<body style="font:18px/1.5 system-ui;padding:32px 20px;text-align:center;color:#0F172A;background:#F8F9FB">
<div style="font-size:3rem">📶</div><h1 style="font-size:1.4rem">Sin conexión</h1>
<p>Esta página no está guardada en su teléfono. Vuelva a intentar cuando tenga señal.</p>
<p><a href="/mi/" style="display:inline-block;padding:14px 22px;background:#0F2942;color:#fff;border-radius:12px;text-decoration:none;font-weight:700">Ir a mi inicio</a></p>
</body></html>`;

self.addEventListener("install", (e) => {
  // cache: "reload" evita guardar una copia vieja que el navegador tuviera en su caché HTTP.
  e.waitUntil(
    caches.open(ESTATICOS)
      .then((c) => c.addAll(ARCHIVOS.map((u) => new Request(u, { cache: "reload" }))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((claves) => Promise.all(claves.filter((k) => k !== ESTATICOS && k !== PAGINAS).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

function esPagina(req) {
  return req.mode === "navigate" || (req.headers.get("accept") || "").includes("text/html");
}

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;
  if (url.pathname.startsWith("/admin/") || url.pathname === "/sw.js") return;

  if (url.pathname.startsWith("/static/") && /\.(css|js)$/.test(url.pathname)) {
    e.respondWith(
      fetch(req, { cache: "no-cache" }).then((resp) => {
        if (resp.ok) { const copia = resp.clone(); caches.open(ESTATICOS).then((c) => c.put(req, copia)); }
        return resp;
      }).catch(() => caches.match(req).then((r) => r || Response.error()))
    );
    return;
  }

  if (url.pathname.startsWith("/static/") || url.pathname.startsWith("/media/")) {
    e.respondWith(
      caches.match(req).then((r) => r || fetch(req).then((resp) => {
        if (resp.ok) { const copia = resp.clone(); caches.open(ESTATICOS).then((c) => c.put(req, copia)); }
        return resp;
      }))
    );
    return;
  }

  if (esPagina(req)) {
    const clave = url.pathname + url.search; // misma clave que usa app.js al pre-cargar
    e.respondWith(
      fetch(req).then((resp) => {
        if (resp.ok && !resp.redirected) {
          const copia = resp.clone();
          caches.open(PAGINAS).then((c) => c.put(clave, copia));
        }
        return resp;
      }).catch(() => caches.open(PAGINAS)
        .then((c) => c.match(clave))
        .then((r) => r || new Response(SIN_CONEXION, { headers: { "Content-Type": "text/html; charset=utf-8" } })))
    );
  }
});

// Pre-carga del calendario del productor (pedida por app.js).
self.addEventListener("message", (e) => {
  const datos = e.data || {};
  if (datos.tipo !== "precargar" || !Array.isArray(datos.urls)) return;
  const urls = datos.urls.filter((u) => typeof u === "string" && u.startsWith("/")).slice(0, 400);
  e.waitUntil(caches.open(PAGINAS).then((cache) => {
    const siguiente = () => {
      const url = urls.shift();
      if (!url) return Promise.resolve();
      return fetch(url, { credentials: "same-origin" })
        .then((r) => { if (r.ok && !r.redirected) return cache.put(url, r); })
        .catch(() => {})
        .then(siguiente);
    };
    return Promise.all([siguiente(), siguiente(), siguiente()]);
  }));
});

// ---------------------------------------------------------------- push
self.addEventListener("push", (e) => {
  let datos = {};
  try { datos = e.data ? e.data.json() : {}; } catch (err) { datos = { titulo: e.data && e.data.text() }; }
  e.waitUntil(self.registration.showNotification(datos.titulo || "AgroValle", {
    body: datos.texto || "",
    icon: "{% static 'img/icono-192.png' %}",
    badge: "{% static 'img/icono-192.png' %}",
    lang: "es",
    data: { url: datos.url || "/avisos/" },
  }));
});

self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const destino = new URL(e.notification.data && e.notification.data.url || "/avisos/", location.origin).href;
  e.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((ventanas) => {
      for (const v of ventanas) {
        if ("focus" in v) { v.navigate(destino); return v.focus(); }
      }
      return self.clients.openWindow(destino);
    })
  );
});
