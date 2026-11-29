/* Constructor de etapas: vista previa de la imagen elegida y foco en el nombre. Solo interfaz. */
(function () {
  "use strict";

  function iniciar() {
    var form = document.querySelector("[data-ce-form]");
    if (!form || form.dataset.ceListo) return;
    form.dataset.ceListo = "1";

    var input = form.querySelector("[data-ce-imagen]");
    var vista = form.querySelector("[data-ce-vista]");
    var vacia = form.querySelector("[data-ce-vacia]");
    var acc = form.querySelector("[data-ce-acc]");
    var original = vista.getAttribute("src");
    var url = null;

    function mostrar(src) {
      vista.hidden = !src;
      if (src) vista.src = src; else vista.removeAttribute("src");
      vacia.hidden = !!src;
      acc.hidden = !src;
    }

    input.addEventListener("change", function () {
      if (url) { URL.revokeObjectURL(url); url = null; }
      var f = input.files && input.files[0];
      if (f) { url = URL.createObjectURL(f); mostrar(url); }
      var quitar = form.querySelector("[data-ce-quitar]");
      if (quitar) quitar.checked = false;
    });

    form.addEventListener("click", function (e) {
      if (e.target.closest("[data-ce-quitar-nueva]")) {
        input.value = "";
        if (url) { URL.revokeObjectURL(url); url = null; }
        mostrar(null);
      }
    });

    form.addEventListener("change", function (e) {
      // Quitar la imagen guardada: se oculta la vista previa; si se desmarca, vuelve.
      if (e.target.matches("[data-ce-quitar]")) {
        vista.hidden = e.target.checked;
        vacia.hidden = !e.target.checked;
        if (!e.target.checked && original) vista.src = original;
      }
    });

    // Tras guardar una etapa, el cursor queda listo en el nombre de la siguiente.
    if (location.hash === "#nueva-etapa" || form.querySelector(".con-error")) {
      var campo = form.querySelector(".con-error input, .con-error textarea") || form.querySelector("#id_nombre");
      if (campo) {
        form.scrollIntoView({ block: "start" });
        campo.focus({ preventScroll: true });
      }
    }
  }

  iniciar();
  document.addEventListener("htmx:afterSettle", iniciar);
})();
