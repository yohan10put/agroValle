/* Ficha del productor (panel/productor): solo interfaz.
 * Los formularios se envían a la misma URL de siempre; aquí solo se pide confirmación,
 * se envían sin recargar, se reemplaza la ficha con la respuesta del servidor y se
 * muestran sus mensajes como avisos breves. Sin JS, todo funciona como formularios normales. */
(function () {
  "use strict";

  function $(sel, raiz) { return (raiz || document).querySelector(sel); }
  function $$(sel, raiz) { return Array.prototype.slice.call((raiz || document).querySelectorAll(sel)); }
  function avisar(texto, tipo) { if (window.avisar) window.avisar(texto, tipo); }
  function ficha() { return $("[data-pp]"); }

  // ---------------------------------------------------------------- arranque por carga
  function iniciar() {
    var f = ficha();
    if (!f) return;
    // "Guardar" se activa solo cuando se cambia el agrónomo (salvo si volvió con error).
    var form = $("[data-pp-agro]", f);
    if (form) {
      var sel = $("select", form), btn = $("[data-pp-guardar]", form);
      sel.dataset.inicial = sel.value;
      btn.disabled = !$(".pp-nota", form);
    }
  }

  // Los escuchadores van en document una sola vez (hx-boost vuelve a ejecutar este archivo).
  if (!window.__ppFicha) {
    window.__ppFicha = true;

    document.addEventListener("change", function (e) {
      var sel = e.target.closest("[data-pp-agro] select");
      if (!sel) return;
      var btn = $("[data-pp-guardar]", sel.form);
      btn.disabled = sel.value === sel.dataset.inicial;
    });

    document.addEventListener("submit", function (e) {
      var form = e.target.closest("[data-pp-form]");
      if (!form || !ficha() || !window.fetch) return;
      e.preventDefault();
      cerrarMenus();
      var titulo = form.dataset.confirmarTitulo;
      var pedir = titulo && window.confirmar
        ? window.confirmar({
            titulo: titulo,
            detalle: form.dataset.confirmarDetalle,
            boton: form.dataset.confirmarBoton,
            peligro: !!form.dataset.confirmarPeligro,
          })
        : Promise.resolve(true);
      pedir.then(function (si) { if (si) enviar(form); });
    });

    document.addEventListener("click", function (e) {
      var t = e.target;

      var copiar = t.closest("[data-pp-copiar]");
      if (copiar) { copiarTexto(copiar.dataset.ppCopiar); cerrarMenus(); return; }

      var abrir = t.closest("[data-pp-abrir]");
      if (abrir) { abrirDialogo(document.getElementById(abrir.dataset.ppAbrir)); return; }

      var ciclo = t.closest("[data-pp-ciclo]");
      if (ciclo) { mostrarCiclo(ciclo); return; }

      if (t.closest("[data-pp-cerrar]")) { var d = t.closest("dialog"); if (d) d.close(); return; }

      // Clic en el fondo de una ventana de la ficha: se cierra.
      if (t.matches && t.matches("dialog.pp-dlg[open]")) {
        var r = t.getBoundingClientRect();
        var fuera = e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
        if (fuera) t.close();
        return;
      }

      // Clic fuera del menú ⋮: se cierra.
      if (!t.closest("[data-pp-menu]")) cerrarMenus();
    });

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") cerrarMenus();
    });

    // Navegación con hx-boost: volver a preparar la ficha si aparece.
    document.addEventListener("htmx:afterSettle", iniciar);
  }

  // ---------------------------------------------------------------- envío sin recargar
  function enviar(form) {
    var botones = $$("button", form);
    botones.forEach(function (b) { b.disabled = true; });
    fetch(form.action || location.href, {
      method: "POST",
      body: new FormData(form),
      credentials: "same-origin",
      headers: { "X-Requested-With": "fetch" },
    })
      .then(function (r) {
        if (!r.ok) throw new Error("HTTP " + r.status);
        return r.text();
      })
      .then(function (html) {
        var doc = new DOMParser().parseFromString(html, "text/html");
        var nueva = doc.querySelector("[data-pp]");
        if (!nueva) throw new Error("sin ficha");
        ficha().replaceWith(nueva);
        if (window.htmx && window.htmx.process) window.htmx.process(nueva);
        iniciar();
        // Los mensajes que el servidor puso en la página se muestran como avisos breves.
        $$(".avisos-pagina .aviso", doc).forEach(function (a) {
          var tipo = a.classList.contains("error") ? "error" : a.classList.contains("warning") ? "alerta" : "exito";
          avisar(a.textContent.trim(), tipo);
        });
      })
      .catch(function () {
        // Si algo falla, se envía como formulario normal (recarga la página).
        botones.forEach(function (b) { b.disabled = false; });
        HTMLFormElement.prototype.submit.call(form);
      });
  }

  // ---------------------------------------------------------------- utilidades
  function cerrarMenus() {
    $$("[data-pp-menu][open]").forEach(function (m) { m.open = false; });
  }

  function copiarTexto(texto) {
    var ok = function () { avisar("Celular " + texto + " copiado.", "exito"); };
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(texto).then(ok, function () { copiarViejo(texto) ? ok() : avisar("No se pudo copiar.", "alerta"); });
    } else if (copiarViejo(texto)) {
      ok();
    } else {
      avisar("No se pudo copiar.", "alerta");
    }
  }

  function copiarViejo(texto) {
    var t = document.createElement("textarea");
    t.value = texto;
    t.setAttribute("readonly", "");
    t.style.position = "fixed";
    t.style.opacity = "0";
    document.body.appendChild(t);
    t.select();
    var ok = false;
    try { ok = document.execCommand("copy"); } catch (err) { ok = false; }
    t.remove();
    return ok;
  }

  function abrirDialogo(d) {
    if (!d) return;
    cerrarMenus();
    if (typeof d.showModal === "function") d.showModal(); else d.setAttribute("open", "");
  }

  function mostrarCiclo(btn) {
    var d = document.getElementById("pp-dlg-ciclo");
    if (!d) { location.href = btn.dataset.url; return; }
    var v = btn.dataset;
    var poner = function (clave, texto) { var el = $('[data-c="' + clave + '"]', d); if (el) el.textContent = texto; };
    poner("emoji", v.emoji);
    poner("cultivo", v.cultivo);
    poner("parcela", "Parcela " + v.parcela);
    poner("pct", v.pct + "%");
    poner("estado", v.estado);
    poner("desde", v.desde);
    poner("superficie", v.superficie ? v.superficie + " ha" : "—");
    var n = parseInt(v.atrasadas, 10) || 0;
    poner("atrasadas", n ? n + (n === 1 ? " actividad" : " actividades") : "Ninguna");
    $('[data-c="atrasadas"]', d).classList.toggle("pp-atraso", n > 0);
    $('[data-c="barra"]', d).style.width = v.pct + "%";
    $("[data-c-prox]", d).hidden = !v.prox;
    poner("prox", v.prox || "");
    $('[data-c="url"]', d).href = v.url;
    abrirDialogo(d);
  }

  iniciar();
})();
