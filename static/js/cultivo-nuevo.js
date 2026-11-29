/* Nuevo cultivo: agregar y quitar tarjetas de etapa, numerarlas y ver la imagen elegida.
 * El servidor recibe un formset normal (prefijo "etapas"); una tarjeta quitada se vacía y
 * se oculta, y el servidor la ignora por estar vacía. Solo interfaz. */
(function () {
  "use strict";

  function iniciar() {
    var form = document.querySelector("[data-cn-form]");
    if (!form || form.dataset.cnListo) return;
    form.dataset.cnListo = "1";

    var lista = form.querySelector("[data-cn-lista]");
    var molde = form.querySelector("[data-cn-molde]");
    var total = form.querySelector('input[name="etapas-TOTAL_FORMS"]');
    var cuenta = form.querySelector("[data-cn-cuenta]");
    var boton = form.querySelector("[data-cn-boton]");
    var maximo = parseInt((form.querySelector('input[name="etapas-MAX_NUM_FORMS"]') || {}).value, 10) || 40;

    function visibles() {
      return Array.prototype.filter.call(lista.querySelectorAll("[data-cn-etapa]"), function (t) { return !t.hidden; });
    }

    function numerar() {
      var ts = visibles();
      ts.forEach(function (t, i) {
        t.querySelector("[data-cn-num]").textContent = i + 1;
        t.querySelector("[data-cn-titulo]").textContent = i === 0 ? "Primera etapa" : "Etapa " + (i + 1);
        t.querySelector("[data-cn-quitar]").hidden = i === 0; // la primera no se quita
      });
      var n = ts.length;
      var txt = n + (n === 1 ? " etapa" : " etapas");
      cuenta.textContent = txt;
      boton.textContent = "Crear cultivo con " + txt;
    }

    form.querySelector("[data-cn-agregar]").addEventListener("click", function () {
      var i = parseInt(total.value, 10);
      if (i >= maximo) { if (window.avisar) window.avisar("Llegó al máximo de etapas.", "alerta"); return; }
      var html = molde.innerHTML.replace(/__prefix__/g, String(i));
      var caja = document.createElement("div");
      caja.innerHTML = html.trim();
      var tarjeta = caja.firstElementChild;
      lista.appendChild(tarjeta);
      total.value = i + 1;
      numerar();
      tarjeta.scrollIntoView({ behavior: "smooth", block: "start" });
      var nombre = tarjeta.querySelector('input[type="text"]');
      if (nombre) setTimeout(function () { nombre.focus({ preventScroll: true }); }, 250);
    });

    form.addEventListener("click", function (e) {
      var q = e.target.closest("[data-cn-quitar]");
      if (!q) return;
      var t = q.closest("[data-cn-etapa]");
      // Se vacía y se oculta: el servidor ignora las tarjetas vacías.
      t.querySelectorAll("input:not([type=hidden]), textarea").forEach(function (c) { c.value = ""; });
      t.hidden = true;
      numerar();
    });

    form.addEventListener("change", function (e) {
      var input = e.target.closest("[data-cn-imagen]");
      if (!input) return;
      var zona = input.parentNode;
      var vista = zona.querySelector("[data-cn-vista]");
      var vacia = zona.querySelector("[data-cn-vacia]");
      if (vista.dataset.url) URL.revokeObjectURL(vista.dataset.url);
      var f = input.files && input.files[0];
      if (f) {
        vista.dataset.url = URL.createObjectURL(f);
        vista.src = vista.dataset.url;
        vista.hidden = false;
        vacia.hidden = true;
      } else {
        vista.hidden = true;
        vacia.hidden = false;
      }
    });

    numerar();
    var err = form.querySelector("[data-cn-errores]");
    if (err) err.focus();
  }

  iniciar();
  document.addEventListener("htmx:afterSettle", iniciar);
})();
