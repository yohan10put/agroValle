/* Vista previa de las fotos elegidas antes de subirlas.
   <input type="file" multiple data-fotos-previa> dentro de un <form> que tiene
   [data-fotos-lista] (miniaturas), [data-fotos-acciones] (se muestra si hay fotos),
   [data-fotos-cuenta] (texto "3 fotos") y [data-fotos-limpiar] (quita todas).
   Cada miniatura tiene una ✕ para quitar solo esa foto. */
(function () {
  "use strict";

  function pintar(input) {
    var form = input.form || input.closest("form");
    if (!form) return;
    var lista = form.querySelector("[data-fotos-lista]");
    var acciones = form.querySelector("[data-fotos-acciones]");
    var cuenta = form.querySelector("[data-fotos-cuenta]");
    if (!lista) return;
    (input._urls || []).forEach(URL.revokeObjectURL);
    input._urls = [];
    lista.innerHTML = "";
    var archivos = Array.prototype.slice.call(input.files || []);
    archivos.forEach(function (f, i) {
      var li = document.createElement("li");
      li.className = "fp-item";
      if (/^image\//.test(f.type)) {
        var url = URL.createObjectURL(f);
        input._urls.push(url);
        var img = document.createElement("img");
        img.src = url;
        img.alt = "";
        li.appendChild(img);
      } else {
        li.classList.add("fp-mala");
        li.textContent = "No es imagen";
      }
      var nombre = document.createElement("span");
      nombre.className = "fp-nombre";
      nombre.textContent = f.name;
      li.appendChild(nombre);
      var quitar = document.createElement("button");
      quitar.type = "button";
      quitar.className = "fp-quitar";
      quitar.setAttribute("aria-label", "Quitar " + f.name);
      quitar.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';
      quitar.addEventListener("click", function () { quitarUna(input, i); });
      li.appendChild(quitar);
      lista.appendChild(li);
    });
    if (acciones) acciones.hidden = archivos.length === 0;
    if (cuenta) cuenta.textContent = archivos.length + (archivos.length === 1 ? " foto" : " fotos");
  }

  function quitarUna(input, indice) {
    if (typeof DataTransfer !== "function") { input.value = ""; pintar(input); return; }
    var dt = new DataTransfer();
    Array.prototype.forEach.call(input.files, function (f, i) { if (i !== indice) dt.items.add(f); });
    input.files = dt.files;
    pintar(input);
  }

  // Foto única (input[data-foto-unica]): muestra la imagen elegida en [data-foto-unica-img]
  function pintarUnica(input) {
    var label = document.querySelector('label[for="' + input.id + '"]');
    var img = label && label.querySelector("[data-foto-unica-img]");
    if (!img) return;
    var f = input.files && input.files[0];
    if (!f || !/^image\//.test(f.type)) return;
    if (input._url) URL.revokeObjectURL(input._url);
    input._url = URL.createObjectURL(f);
    img.src = input._url;
    img.hidden = false;
    label.classList.add("con-foto");
  }

  document.addEventListener("change", function (e) {
    if (e.target.matches && e.target.matches("input[type=file][data-foto-unica]")) pintarUnica(e.target);
    if (e.target.matches && e.target.matches("input[type=file][data-fotos-previa]")) pintar(e.target);
  });

  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-fotos-limpiar]");
    if (!b) return;
    var input = b.form && b.form.querySelector("input[data-fotos-previa]");
    if (input) { input.value = ""; pintar(input); }
  });

  // Soltar fotos sobre la zona (escritorio)
  document.addEventListener("dragover", function (e) {
    var zona = e.target.closest && e.target.closest("[data-fotos-zona]");
    if (zona) { e.preventDefault(); zona.classList.add("arrastrando"); }
  });
  document.addEventListener("dragleave", function (e) {
    var zona = e.target.closest && e.target.closest("[data-fotos-zona]");
    if (zona) zona.classList.remove("arrastrando");
  });
  document.addEventListener("drop", function (e) {
    var zona = e.target.closest && e.target.closest("[data-fotos-zona]");
    if (!zona) return;
    e.preventDefault();
    zona.classList.remove("arrastrando");
    var input = document.getElementById(zona.getAttribute("for"));
    if (input && e.dataTransfer && e.dataTransfer.files.length) {
      input.files = e.dataTransfer.files;
      input.dispatchEvent(new Event("change", { bubbles: true }));
    }
  });
})();
