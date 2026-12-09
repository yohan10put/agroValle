/* Ventana flotante: <a data-ventana href="..."> abre esa página dentro de un diálogo
   en lugar de navegar. Al guardar, si el servidor redirige se recarga la página
   de fondo (con su mensaje); si hay errores, se muestran en la misma ventana.
   Sin JS, el enlace sigue llevando a su página. */
(function () {
  "use strict";

  var dlg = null;

  function crear() {
    if (dlg) return dlg;
    dlg = document.createElement("dialog");
    dlg.className = "dialogo ventana";
    dlg.setAttribute("aria-label", "Ventana");
    dlg.innerHTML =
      '<button type="button" class="ventana-cerrar" aria-label="Cerrar" data-ventana-cerrar>' +
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button>' +
      '<div class="ventana-cuerpo" data-ventana-cuerpo></div>';
    document.body.appendChild(dlg);
    dlg.addEventListener("click", function (e) {
      if (e.target === dlg || e.target.closest("[data-ventana-cerrar]")) dlg.close();
    });
    return dlg;
  }

  function pintar(html, url) {
    var doc = new DOMParser().parseFromString(html, "text/html");
    var parte = doc.querySelector("main .ce, main .form-pagina") || doc.querySelector("main");
    if (!parte) { location.href = url; return; }
    // Dentro de la ventana no hacen falta "Volver" ni pasar a otras etapas.
    parte.querySelectorAll(".volver, .ve-nav, script").forEach(function (n) { n.remove(); });
    // "Cancelar" cierra la ventana.
    parte.querySelectorAll(".ce-nueva-pie a.ce-btn").forEach(function (a) {
      a.removeAttribute("href");
      a.setAttribute("role", "button");
      a.setAttribute("tabindex", "0");
      a.setAttribute("data-ventana-cerrar", "");
    });
    // "Editar etapa" dentro de "Ver etapa" se abre en la misma ventana.
    parte.querySelectorAll(".ve-acc a[href$='/editar/']").forEach(function (a) { a.setAttribute("data-ventana", ""); });
    var cuerpo = dlg.querySelector("[data-ventana-cuerpo]");
    cuerpo.innerHTML = "";
    cuerpo.appendChild(document.adoptNode(parte));
    dlg._url = url;
    var tit = cuerpo.querySelector("h1");
    if (tit) dlg.setAttribute("aria-label", tit.textContent.trim());
    // Vista previa de imagen y demás ayudas del formulario
    document.dispatchEvent(new Event("htmx:afterSettle"));
    cuerpo.scrollTop = 0;
    dlg.scrollTop = 0;
  }

  function abrir(url) {
    crear();
    dlg.classList.add("cargando");
    if (!dlg.open) dlg.showModal();
    fetch(url, { credentials: "same-origin" })
      .then(function (r) {
        if (!r.ok) throw new Error(r.status);
        return r.text();
      })
      .then(function (html) { dlg.classList.remove("cargando"); pintar(html, url); })
      .catch(function () { location.href = url; });
  }

  document.addEventListener("click", function (e) {
    var a = e.target.closest("a[data-ventana]");
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
    if (typeof HTMLDialogElement !== "function") return;
    e.preventDefault();
    crear();
    // data-ventana-ir: al guardar, ir a la página que devuelve el servidor (p. ej. la ficha nueva)
    if (!dlg.open) dlg._ir = a.hasAttribute("data-ventana-ir");
    abrir(a.href);
  });

  document.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && e.target.matches && e.target.matches("[data-ventana-cerrar][role=button]")) dlg.close();
  });

  // Guardar sin salir de la ventana
  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (!dlg || !dlg.open || !dlg.contains(form) || !form.matches("[data-ce-form], [data-ventana-form]")) return;
    e.preventDefault();
    var boton = form.querySelector("[type=submit]");
    if (boton) boton.disabled = true;
    fetch(form.getAttribute("action") || dlg._url, {
      method: "POST",
      body: new FormData(form),
      credentials: "same-origin",
    })
      .then(function (r) {
        // Guardado: se recarga la página de fondo, que muestra el aviso "guardado".
        if (r.redirected) { if (dlg._ir) location.href = r.url; else location.reload(); return null; }
        return r.text();
      })
      .then(function (html) { if (html !== null) pintar(html, dlg._url); })
      .catch(function () { if (boton) boton.disabled = false; form.submit(); });
  });
})();
