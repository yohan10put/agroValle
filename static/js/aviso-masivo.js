/* Aviso masivo / alerta fitosanitaria: contadores, plantillas rápidas, filtros,
   alcance en vivo (GET /alertas/alcance/), foto, vista previa y confirmación.
   Se carga solo en templates/alertas/nueva.html; con hx-boost htmx lo vuelve a ejecutar. */
(function () {
  "use strict";
  var raiz = document.querySelector("[data-am]");
  if (!raiz || raiz.dataset.listo) return;
  raiz.dataset.listo = "1";

  var form = raiz.querySelector("#am-form");
  var $ = function (sel, ctx) { return (ctx || raiz).querySelector(sel); };
  var $$ = function (sel, ctx) { return Array.prototype.slice.call((ctx || raiz).querySelectorAll(sel)); };
  var campo = function (nombre) { return form.elements[nombre]; };
  var URGENCIAS = { alta: "Alta / Urgente", preventiva: "Preventiva", informativa: "Informativa" };
  var plantillas = {};
  try { JSON.parse(document.getElementById("am-plantillas").textContent).forEach(function (p) { plantillas[p.id] = p; }); } catch (e) {}

  // ---------------------------------------------------------------- utilidades
  function marcados(nombre) { return $$('input[name="' + nombre + '"]:checked'); }
  function nombres(nombre) { return marcados(nombre).map(function (i) { return i.dataset.nombre; }); }
  function lista(arr, vacio) { return arr.length ? arr.join(", ") : vacio; }
  function fechaISO(d) {
    var m = String(d.getMonth() + 1).padStart(2, "0"), dia = String(d.getDate()).padStart(2, "0");
    return d.getFullYear() + "-" + m + "-" + dia;
  }
  function fechaBonita(iso) {
    if (!iso) return "—";
    var p = iso.split("-");
    return p.length === 3 ? p[2] + "/" + p[1] + "/" + p[0] : iso;
  }
  function sumarDias(n) {
    var base = (raiz.dataset.hoy || fechaISO(new Date())).split("-");
    var d = new Date(+base[0], +base[1] - 1, +base[2]);
    d.setDate(d.getDate() + n);
    return fechaISO(d);
  }
  function tipoElegido() {
    var r = $('input[name="tipo"]:checked');
    if (!r) return { emoji: "📢", texto: "Aviso" };
    var etq = r.closest("label");
    return { emoji: $(".am-tipo-ico", etq).textContent.trim(), texto: $(".am-tipo-txt", etq).textContent.trim() };
  }

  // ---------------------------------------------------------------- contadores
  function contar() {
    $$("[data-contador]").forEach(function (c) {
      var el = document.getElementById(c.dataset.contador);
      if (!el) return;
      var max = +el.getAttribute("maxlength") || 0;
      c.textContent = el.value.length + " / " + max;
      c.classList.toggle("cerca", max && el.value.length >= max * 0.9);
    });
  }

  // ------------------------------------------------- "Todas" y estados de chips
  function sincronizarTodas() {
    $$("[data-todas]").forEach(function (b) {
      b.setAttribute("aria-pressed", marcados(b.dataset.todas).length ? "false" : "true");
    });
    var segmentado = marcados("zonas").length || marcados("cultivos").length;
    var badge = $("[data-badge]");
    badge.textContent = "Alcance: " + (segmentado ? "Segmentado" : "General");
    badge.classList.toggle("segmentado", !!segmentado);
    var cult = nombres("cultivos");
    $("[data-ayuda-cultivos]").textContent = cult.length
      ? "Solo llega a quienes tienen en curso: " + cult.join(", ") + "."
      : "Llega a todos los productores de las zonas elegidas, cultiven lo que cultiven.";
  }
  raiz.addEventListener("click", function (e) {
    var todas = e.target.closest("[data-todas]");
    if (todas) {
      marcados(todas.dataset.todas).forEach(function (i) { i.checked = false; });
      actualizar();
      return;
    }
    var dias = e.target.closest("[data-dias]");
    if (dias) {
      campo("vigente_hasta").value = sumarDias(+dias.dataset.dias);
      actualizar();
      return;
    }
    var pl = e.target.closest("[data-plantilla]");
    if (pl) aplicarPlantilla(plantillas[pl.dataset.plantilla], pl);
  });

  // ------------------------------------------------------------- plantillas
  function aplicarPlantilla(p, boton) {
    if (!p) return;
    var tipo = $('input[name="tipo"][value="' + p.tipo + '"]');
    if (tipo) tipo.checked = true;
    campo("urgencia").value = p.urgencia;
    campo("titulo").value = p.titulo;
    campo("mensaje").value = p.mensaje;
    campo("vigente_hasta").value = sumarDias(p.dias);
    var zonasReq = $('input[name="zonas"]') && !$("[data-todas='zonas']");
    if (p.zonas.length || !zonasReq) {
      $$('input[name="zonas"]').forEach(function (i) { i.checked = p.zonas.indexOf(+i.value) !== -1; });
    }
    $$('input[name="cultivos"]').forEach(function (i) { i.checked = p.cultivos.indexOf(+i.value) !== -1; });
    $$("[data-plantilla]").forEach(function (b) { b.setAttribute("aria-pressed", b === boton ? "true" : "false"); });
    actualizar();
    campo("titulo").focus();
  }

  // ------------------------------------------------------------ alcance en vivo
  var n = +raiz.dataset.total || 0, pedido = 0, espera;
  function pintarN() {
    $$("[data-n]").forEach(function (el) { el.textContent = n; });
    $$("[data-n-palabra]").forEach(function (el) { el.textContent = n === 1 ? "productor" : "productores"; });
  }
  function pedirAlcance() {
    clearTimeout(espera);
    espera = setTimeout(function () {
      var q = new URLSearchParams();
      marcados("zonas").forEach(function (i) { q.append("zonas", i.value); });
      marcados("cultivos").forEach(function (i) { q.append("cultivos", i.value); });
      var mio = ++pedido;
      raiz.classList.add("calculando");
      fetch(raiz.dataset.alcanceUrl + "?" + q.toString(), { headers: { Accept: "application/json" }, credentials: "same-origin" })
        .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
        .then(function (d) { if (mio === pedido) { n = d.productores; pintarN(); } })
        .catch(function () { /* sin conexión: se queda el último número */ })
        .finally(function () { if (mio === pedido) raiz.classList.remove("calculando"); });
    }, 150);
  }

  // ------------------------------------------------------------- vista previa
  function vistaPrevia() {
    var t = tipoElegido();
    var urg = campo("urgencia").value || "preventiva";
    var titulo = campo("titulo").value.trim() || "Título del aviso";
    var mensaje = campo("mensaje").value.trim() || "El mensaje aparecerá aquí.";
    $("[data-p-push]").dataset.urgencia = urg;
    $("[data-p-tarjeta]").dataset.urgencia = urg;
    $("[data-p-urg]").textContent = URGENCIAS[urg] || urg;
    $("[data-p-push-titulo]").textContent = (urg === "alta" ? "⚠️ URGENTE · " : "") + t.texto + ": " + titulo;
    $("[data-p-push-texto]").textContent = mensaje.length > 90 ? mensaje.slice(0, 89) + "…" : mensaje;
    $("[data-p-tipo]").textContent = t.emoji + " " + t.texto;
    $("[data-p-fecha]").textContent = fechaBonita(campo("vigente_hasta").value);
    $("[data-p-titulo]").textContent = titulo;
    $("[data-p-mensaje]").textContent = mensaje;
    var etqs = $("[data-p-etqs]");
    etqs.textContent = "";
    var z = nombres("zonas"), c = nombres("cultivos");
    (z.length ? z : ["Todas las zonas"]).concat(c.length ? c : ["Todos los cultivos"]).forEach(function (txt) {
      var s = document.createElement("span");
      s.textContent = txt;
      etqs.appendChild(s);
    });
    $("[data-res-zonas]").textContent = lista(z, "Todas");
    $("[data-res-cultivos]").textContent = lista(c, "Todos");
  }

  // ------------------------------------------------------------------- foto
  var inputFoto = $("#id_foto"), urlFoto = null;
  function pintarFoto() {
    var archivo = inputFoto.files && inputFoto.files[0];
    if (urlFoto) { URL.revokeObjectURL(urlFoto); urlFoto = null; }
    $("[data-foto-vacia]").hidden = !!archivo;
    $("[data-foto-lista]").hidden = !archivo;
    var prev = $("[data-p-foto]");
    if (!archivo) { prev.hidden = true; prev.removeAttribute("src"); return; }
    urlFoto = URL.createObjectURL(archivo);
    $("[data-foto-img]").src = urlFoto;
    $("[data-foto-nombre]").textContent = archivo.name;
    $("[data-foto-peso]").textContent = Math.max(1, Math.round(archivo.size / 1024)) + " KB";
    prev.src = urlFoto;
    prev.hidden = false;
  }
  inputFoto.addEventListener("change", pintarFoto);
  // app.js comprime la foto y reemplaza el archivo sin avisar: se vuelve a pintar el peso.
  new MutationObserver(function () { if (inputFoto.files && inputFoto.files[0]) pintarFoto(); })
    .observe($("[data-am-foto]"), { childList: true, subtree: true, characterData: true });
  $("[data-foto-quitar]").addEventListener("click", function () {
    inputFoto.value = "";
    var aviso = $(".ayuda-foto");
    if (aviso) aviso.remove();
    pintarFoto();
  });

  // ------------------------------------------------------- confirmación y envío
  var dlg = $("#am-confirmar");
  form.addEventListener("submit", function (e) {
    if (form.dataset.confirmado) { delete form.dataset.confirmado; return; }
    // Detenerlo aquí: si no, app.js lo marca como "enviando" y bloquea el envío confirmado.
    e.preventDefault();
    e.stopPropagation();
    if (!dlg || typeof dlg.showModal !== "function") {
      if (window.confirm("¿Enviar la alerta a " + n + " productores?")) { form.dataset.confirmado = "1"; form.submit(); }
      return;
    }
    var t = tipoElegido();
    $("[data-r-n]", dlg).textContent = n + (n === 1 ? " productor" : " productores");
    $("[data-r-tipo]", dlg).textContent = t.emoji + " " + t.texto;
    $("[data-r-urg]", dlg).textContent = URGENCIAS[campo("urgencia").value] || "";
    $("[data-r-zonas]", dlg).textContent = lista(nombres("zonas"), "Todas las zonas");
    $("[data-r-cultivos]", dlg).textContent = lista(nombres("cultivos"), "Todos los cultivos");
    $("[data-r-fecha]", dlg).textContent = fechaBonita(campo("vigente_hasta").value);
    dlg.showModal();
    $("[data-r-si]", dlg).focus();
  }, true);
  $("[data-r-no]", dlg).addEventListener("click", function () { dlg.close(); });
  $("[data-r-si]", dlg).addEventListener("click", function () {
    var si = this;
    si.disabled = true;
    si.textContent = "Enviando…";
    form.dataset.confirmado = "1";
    dlg.close();
    if (form.requestSubmit) form.requestSubmit(); else form.submit();
  });

  // -------------------------------------------------------------- arranque
  function actualizar() { contar(); sincronizarTodas(); vistaPrevia(); pedirAlcance(); }
  form.addEventListener("input", function () { contar(); vistaPrevia(); });
  form.addEventListener("change", function (e) {
    if (e.target.name === "zonas" || e.target.name === "cultivos") { sincronizarTodas(); pedirAlcance(); }
    vistaPrevia();
  });
  pintarN();
  pintarFoto();
  actualizar();
})();
