/* Detalle de consulta: toast del mensaje flash, scroll al último mensaje,
   lightbox de fotos, respuestas rápidas, vista previa del adjunto y Ctrl+Enter.
   Se carga solo en templates/consultas/detalle.html; con hx-boost htmx lo vuelve a ejecutar. */
(function () {
  "use strict";
  var raiz = document.querySelector("[data-cd]");
  if (!raiz || raiz.dataset.listo) return;
  raiz.dataset.listo = "1";
  var $ = function (sel, ctx) { return (ctx || raiz).querySelector(sel); };

  // ------------------------------------------------- toast: se va a los 3 s
  // (la posición flotante la da el CSS; aquí solo se ocultan)
  Array.prototype.forEach.call(document.querySelectorAll(".avisos-pagina > .aviso:not(.error)"), function (aviso) {
    setTimeout(function () {
      aviso.classList.add("cd-saliendo");
      setTimeout(function () { aviso.remove(); }, 300);
    }, 3000);
  });

  // ------------------------------------------------- hilo: ir al último mensaje
  var hilo = $("[data-cd-hilo]");
  // El hilo ya no tiene barra propia: se baja la página hasta el último mensaje.
  function alFinal() {
    if (!hilo) return;
    hilo.scrollTop = hilo.scrollHeight;
    var ultimo = hilo.lastElementChild;
    if (ultimo) window.scrollTo(0, ultimo.getBoundingClientRect().bottom + window.scrollY - window.innerHeight + 140);
  }
  alFinal();
  // las fotos cargan después y cambian el alto
  Array.prototype.forEach.call(hilo ? hilo.querySelectorAll("img") : [], function (img) {
    if (!img.complete) img.addEventListener("load", alFinal, { once: true });
  });

  // ------------------------------------------------------------- lightbox
  var caja = $("[data-cd-lightbox]");
  var grande = $("[data-cd-lightbox-img]");
  raiz.addEventListener("click", function (e) {
    var boton = e.target.closest("[data-ampliar]");
    if (boton && !boton.classList.contains("rota")) {
      grande.src = boton.dataset.ampliar;
      if (typeof caja.showModal === "function") caja.showModal();
      else window.open(boton.dataset.ampliar, "_blank");
      return;
    }
    if (e.target.closest("[data-cd-cerrar]") || e.target === caja) caja.close();  // ×, o clic fuera de la foto
  });
  caja.addEventListener("close", function () { grande.removeAttribute("src"); caja.classList.remove("rota"); });  // Esc también cierra (nativo)
  grande.addEventListener("error", function () { if (grande.getAttribute("src")) caja.classList.add("rota"); });
  grande.addEventListener("load", function () { caja.classList.remove("rota"); });

  var form = $("[data-cd-form]");
  if (!form) return;  // consulta cerrada
  var texto = form.elements.texto;

  // ------------------------------------------------------ respuestas rápidas
  form.addEventListener("click", function (e) {
    var b = e.target.closest("[data-rapida]");
    if (!b) return;
    var base = b.dataset.rapida;
    texto.value = texto.value.trim() ? texto.value.replace(/\s+$/, "") + "\n\n" + base : base;
    texto.focus();
    texto.setSelectionRange(texto.value.length, texto.value.length);
  });

  // ------------------------------------------------------ adjunto con vista previa
  var foto = form.elements.foto, barra = $("[data-cd-adjunto]"), url = null;
  function pintarAdjunto() {
    var f = foto.files && foto.files[0];
    if (url) { URL.revokeObjectURL(url); url = null; }
    barra.hidden = !f;
    if (!f) return;
    url = URL.createObjectURL(f);
    $("[data-cd-adjunto-img]").src = url;
    $("[data-cd-adjunto-nombre]").textContent = f.name + " · " + Math.max(1, Math.round(f.size / 1024)) + " KB";
  }
  foto.addEventListener("change", pintarAdjunto);
  // app.js comprime la foto y reemplaza el archivo: se actualiza el peso
  new MutationObserver(function () { if (foto.files && foto.files[0]) pintarAdjunto(); })
    .observe(form, { childList: true, subtree: true, characterData: true });
  $("[data-cd-quitar]").addEventListener("click", function () {
    foto.value = "";
    var aviso = form.querySelector(".ayuda-foto");
    if (aviso) aviso.remove();
    pintarAdjunto();
  });

  // ------------------------------------------------------ caja que crece al escribir (como WhatsApp)
  function crecer() { texto.style.height = "auto"; texto.style.height = Math.min(texto.scrollHeight, 160) + "px"; }
  texto.addEventListener("input", crecer);
  form.addEventListener("click", function (e) { if (e.target.closest("[data-rapida]")) crecer(); });
  crecer();

  // ------------------------------------------------------ Ctrl + Enter
  texto.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      if (form.requestSubmit) form.requestSubmit(); else form.submit();
    }
  });
})();
