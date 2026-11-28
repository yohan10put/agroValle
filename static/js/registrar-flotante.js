/* "Registrar productor" en una ventana flotante (agrónomo y admin). Solo interfaz:
 * - Al pulsar cualquier enlace a /agronomo/productores/nuevo/ se trae ese formulario y se
 *   abre encima de la pantalla actual, sin salir de ella.
 * - Si se entra directo a esa dirección, el mismo formulario se abre como ventana.
 * - El formulario se envía a la misma URL de siempre. Si hay errores, se muestran dentro de
 *   la ventana; si sale bien, se va a la ficha del productor como antes.
 * Sin JS (o si algo falla) todo funciona como página normal. */
(function () {
  "use strict";
  if (window.__rpFlotante) return;
  window.__rpFlotante = true;

  var RUTA = "/agronomo/productores/nuevo/";

  function ruta(href) {
    try { return new URL(href, location.href).pathname; } catch (e) { return ""; }
  }

  // ------------------------------------------------ abrir desde cualquier pantalla
  document.addEventListener("click", function (e) {
    // Cerrar la ventana flotante (Cancelar / ✕): antes que hx-boost, que navegaría.
    var cerrar = e.target.closest && e.target.closest("[data-rp-flotante] [data-rp-cerrar]");
    if (cerrar) {
      e.preventDefault();
      e.stopPropagation();
      cerrar.closest("dialog").close();
      return;
    }
    var a = e.target.closest && e.target.closest("a[href]");
    if (!a || a.target === "_blank" || e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
    if (ruta(a.href) !== RUTA || location.pathname === RUTA || !window.fetch) return;
    if (!window.HTMLDialogElement) return;
    e.preventDefault();
    e.stopPropagation(); // que hx-boost no navegue
    abrir(a.href);
  }, true);

  function abrir(url) {
    fetch(url, { credentials: "same-origin" })
      .then(function (r) {
        if (!r.ok || ruta(r.url) !== RUTA) throw new Error("no es el formulario");
        return r.text();
      })
      .then(function (html) {
        var doc = new DOMParser().parseFromString(html, "text/html");
        var dlg = doc.querySelector("[data-rp]");
        if (!dlg) throw new Error("sin formulario");
        var viejo = document.querySelector("[data-rp-flotante]");
        if (viejo) viejo.remove();
        dlg = document.importNode(dlg, true);
        dlg.removeAttribute("open");
        dlg.removeAttribute("id");
        dlg.setAttribute("data-rp-flotante", "");
        document.body.appendChild(dlg);
        dlg.addEventListener("close", function () { dlg.remove(); });
        dlg.showModal();
        enfocar(dlg);
      })
      .catch(function () { location.href = url; });
  }

  // ------------------------------------------------ entrada directa a la dirección
  function prepararPagina() {
    var dlg = document.querySelector("[data-rp]:not([data-rp-flotante])");
    if (!dlg || dlg.dataset.rpListo || typeof dlg.showModal !== "function") return;
    dlg.dataset.rpListo = "1";
    dlg.removeAttribute("open");
    dlg.showModal();
    // Al cerrarla con Esc se vuelve a "Mis productores".
    dlg.addEventListener("cancel", function (e) {
      e.preventDefault();
      var salir = dlg.querySelector("[data-rp-cerrar]");
      location.href = salir ? salir.href : "/";
    });
    enfocar(dlg);
  }
  document.addEventListener("DOMContentLoaded", prepararPagina);
  document.addEventListener("htmx:afterSettle", prepararPagina);
  if (document.readyState !== "loading") prepararPagina();

  // ------------------------------------------------ dentro de la ventana
  document.addEventListener("click", function (e) {
    var ver = e.target.closest("[data-rp-ver]");
    if (ver) {
      var input = ver.parentNode.querySelector("input");
      var mostrar = input.type === "password";
      input.type = mostrar ? "text" : "password";
      ver.textContent = mostrar ? "Ocultar" : "Mostrar";
      ver.setAttribute("aria-pressed", mostrar ? "true" : "false");
      input.focus();
    }
  });

  document.addEventListener("submit", function (e) {
    var form = e.target.closest("[data-rp-form]");
    if (!form || !window.fetch) return;
    e.preventDefault();
    var dlg = form.closest("dialog");
    var boton = form.querySelector('button[type="submit"]');
    var texto = boton.innerHTML;
    boton.disabled = true;
    boton.textContent = "Creando cuenta…";
    fetch(form.action, { method: "POST", body: new FormData(form), credentials: "same-origin" })
      .then(function (r) {
        if (!r.ok) throw new Error("HTTP " + r.status);
        // Registrado: el servidor redirige a la ficha del productor (con su mensaje).
        if (ruta(r.url) !== RUTA) { location.href = r.url; return null; }
        return r.text();
      })
      .then(function (html) {
        if (html === null) return;
        var nuevo = new DOMParser().parseFromString(html, "text/html").querySelector("[data-rp]");
        if (!nuevo) throw new Error("sin formulario");
        dlg.innerHTML = nuevo.innerHTML; // mismo formulario, ahora con los errores marcados
        enfocar(dlg);
      })
      .catch(function () {
        boton.disabled = false;
        boton.innerHTML = texto;
        HTMLFormElement.prototype.submit.call(form);
      });
  });

  function enfocar(dlg) {
    var err = dlg.querySelector(".con-error input, .con-error select");
    var primero = err || dlg.querySelector("input:not([type=hidden]), select");
    if (err) {
      var aviso = dlg.querySelector("[data-rp-errores]");
      if (aviso) aviso.scrollIntoView({ block: "nearest" });
    }
    if (primero) setTimeout(function () { primero.focus(); }, 30);
  }
})();
