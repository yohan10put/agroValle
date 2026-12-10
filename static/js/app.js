// AgroValle: JS mínimo, sin dependencias (además de htmx).
//  1) Comprime fotos en el celular antes de subirlas.
//  2) Modo sin conexión: los formularios marcados con data-sin-conexion se guardan
//     en el teléfono (IndexedDB) si no hay señal y se envían solos al volver.
//  3) Guarda en el teléfono las páginas del productor para verlas sin señal.
//  4) Notificaciones push (activar/desactivar en la página de Avisos).
(function () {
  "use strict";
  if (window.__agrovalle) return; // ya cargado en esta página
  window.__agrovalle = true;

  var CACHE_PAGINAS = "agrovalle-paginas";
  var PRECARGA_CADA_MS = 20 * 60 * 1000;

  // ---------------------------------------------------------------- utilidades
  function cookie(nombre) {
    var m = document.cookie.match("(^|;)\\s*" + nombre + "=([^;]+)");
    return m ? decodeURIComponent(m[2]) : "";
  }
  function guardarLocal(clave, valor) { try { localStorage.setItem(clave, valor); } catch (e) {} }
  function leerLocal(clave) { try { return localStorage.getItem(clave); } catch (e) { return null; } }
  function esc(t) { var d = document.createElement("div"); d.textContent = t; return d.innerHTML; }

  // ------------------------------------------------------ avisos flotantes
  // avisar(texto, tipo): tipo = "exito" | "alerta" | "error" | "info".
  // Los errores quedan hasta que se cierran; los demás se van solos.
  function avisar(texto, tipo) {
    tipo = tipo || "info";
    var caja = document.getElementById("avisos-flotantes");
    if (!caja) { window.alert(texto); return; }
    var aviso = document.createElement("div");
    aviso.className = "aviso " + tipo;
    aviso.setAttribute("role", tipo === "error" ? "alert" : "status");
    aviso.textContent = texto;
    var cerrar = document.createElement("button");
    cerrar.type = "button";
    cerrar.className = "cerrar";
    cerrar.setAttribute("aria-label", "Cerrar aviso");
    cerrar.textContent = "✕";
    aviso.appendChild(cerrar);
    var quitar = function () {
      if (aviso.classList.contains("saliendo")) return;
      aviso.classList.add("saliendo");
      setTimeout(function () { aviso.remove(); }, 200);
    };
    cerrar.addEventListener("click", quitar);
    caja.appendChild(aviso);
    while (caja.children.length > 3) caja.firstElementChild.remove();
    if (tipo !== "error") setTimeout(quitar, 6000);
  }
  window.avisar = avisar;

  // ------------------------------------------------- diálogo de confirmación
  // confirmar({titulo, detalle, boton, peligro}) → Promise<boolean>
  function confirmar(op) {
    var dlg = document.getElementById("confirmar");
    if (!dlg || typeof dlg.showModal !== "function") {
      return Promise.resolve(window.confirm(op.titulo + (op.detalle ? "\n\n" + op.detalle : "")));
    }
    var si = dlg.querySelector('[data-respuesta="si"]');
    var no = dlg.querySelector('[data-respuesta="no"]');
    dlg.querySelector("#confirmar-titulo").textContent = op.titulo || "¿Está seguro?";
    dlg.querySelector("#confirmar-detalle").textContent = op.detalle || "";
    si.textContent = op.boton || "Sí, continuar";
    si.className = op.peligro ? "btn peligro lleno" : "btn";
    var antes = document.activeElement;
    return new Promise(function (resolver) {
      function fin(valor) {
        si.removeEventListener("click", alSi);
        no.removeEventListener("click", alNo);
        dlg.removeEventListener("close", alCerrar);
        if (dlg.open) dlg.close();
        if (antes && antes.focus && document.contains(antes)) antes.focus();
        resolver(valor);
      }
      function alSi() { fin(true); }
      function alNo() { fin(false); }
      function alCerrar() { fin(false); } // Escape
      si.addEventListener("click", alSi);
      no.addEventListener("click", alNo);
      dlg.addEventListener("close", alCerrar);
      dlg.showModal();
      // En acciones peligrosas el foco empieza en "Volver" para no borrar por accidente.
      (op.peligro ? no : si).focus();
    });
  }
  window.confirmar = confirmar;

  // ------------------------------------------------- portada: elegir cultivo
  // El selector en arco cambia el cultivo grande y sus datos.
  document.addEventListener("click", function (e) {
    var opcion = e.target.closest(".portada-opcion");
    if (!opcion) return;
    var portada = opcion.closest("[data-portada]");
    var n = opcion.getAttribute("data-cultivo");
    portada.querySelectorAll(".portada-opcion").forEach(function (b) {
      b.setAttribute("aria-pressed", b === opcion ? "true" : "false");
    });
    portada.querySelectorAll(".portada-figura").forEach(function (f) {
      f.classList.toggle("activa", f.getAttribute("data-cultivo") === n);
    });
    portada.querySelectorAll(".portada-ficha").forEach(function (d) {
      d.hidden = d.getAttribute("data-cultivo") !== n;
    });
  });

  // ------------------------------------------- diálogos simples (publicar, calendario)
  // <a data-abrir-dialogo="id"> abre el <dialog id="id">; sin JS, el enlace va a su página.
  document.addEventListener("click", function (e) {
    var abrir = e.target.closest("[data-abrir-dialogo]");
    if (abrir) {
      var d = document.getElementById(abrir.getAttribute("data-abrir-dialogo"));
      if (d && d.showModal) {
        e.preventDefault();
        // "¿Qué quiere publicar?": preselecciona productor o comprador según la pestaña
        var rol = abrir.getAttribute("data-rol");
        var opcion = rol && d.querySelector("#rol-" + rol);
        if (opcion) opcion.checked = true;
        // Si el botón está dentro de otra ventana abierta, se cierra esa primero.
        var dentro = abrir.closest("dialog[open]");
        if (dentro && dentro !== d) dentro.close();
        if (!d.open) d.showModal();
      }
      return;
    }
    var cerrar = e.target.closest("[data-cerrar-dialogo]");
    if (cerrar) { cerrar.closest("dialog").close(); return; }
    // Tocar el fondo oscuro cierra el diálogo
    if (e.target.matches("dialog.dialogo-form, dialog.dialogo-calendario, dialog.mk-como-dlg, dialog.cd-evid-dlg")) e.target.close();
  });

  // ---------------------------------------- calculador del calendario (portada)
  function fechaISO(d) {
    return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
  }
  function sumarDias(base, dias) {
    var d = new Date(base.getFullYear(), base.getMonth(), base.getDate());
    d.setDate(d.getDate() + dias);
    return d;
  }
  function textoFecha(d) {
    return d.toLocaleDateString("es-BO", { day: "numeric", month: "short", year: "numeric" });
  }
  function pintarCalendario(dialogo) {
    var datos = dialogo._cultivo;
    var partes = dialogo.querySelector("#cal-fecha").value.split("-");
    var lista = dialogo.querySelector("[data-cal-etapas]");
    lista.innerHTML = "";
    if (partes.length !== 3) return;
    var base = new Date(+partes[0], +partes[1] - 1, +partes[2]);
    datos.etapas.forEach(function (et, i) {
      var li = document.createElement("li");
      var num = document.createElement("span");
      num.className = "cal-num";
      num.textContent = String(i + 1);
      var cuerpo = document.createElement("span");
      var nombre = document.createElement("strong");
      nombre.textContent = et.nombre;
      var fechas = document.createElement("small");
      var desde = sumarDias(base, et.desde), hasta = sumarDias(base, et.hasta);
      fechas.textContent = et.desde === et.hasta ? textoFecha(desde) : textoFecha(desde) + " – " + textoFecha(hasta);
      cuerpo.appendChild(nombre);
      cuerpo.appendChild(fechas);
      li.appendChild(num);
      li.appendChild(cuerpo);
      lista.appendChild(li);
    });
  }
  document.addEventListener("click", function (e) {
    var enlace = e.target.closest("[data-calendario]");
    var dialogo = document.getElementById("dialogo-calendario");
    var fuente = document.getElementById("datos-calendario");
    if (!enlace || !dialogo || !fuente || !dialogo.showModal) return;
    var datos = JSON.parse(fuente.textContent)[enlace.getAttribute("data-calendario")];
    if (!datos || !datos.etapas.length) return;   // sin etapas: va a la ficha
    e.preventDefault();
    dialogo._cultivo = datos;
    dialogo.querySelector("#t-calendario").textContent = "Calendario de " + datos.nombre.toLowerCase();
    dialogo.querySelector("[data-cal-inicio]").textContent = datos.inicio + " · " + datos.etapas.length + " etapas";
    dialogo.querySelector("[data-cal-etiqueta]").textContent =
      datos.inicio === "Trasplante" ? "Fecha de trasplante" : "Fecha de siembra";
    dialogo.querySelector("[data-cal-ficha]").href = enlace.href;
    var fecha = dialogo.querySelector("#cal-fecha");
    if (!fecha.value) fecha.value = fechaISO(new Date());
    pintarCalendario(dialogo);
    dialogo.showModal();
  });
  document.addEventListener("input", function (e) {
    if (e.target.id === "cal-fecha") pintarCalendario(document.getElementById("dialogo-calendario"));
  });

  // ------------------------------------------------ filtros de ofertas (portada)
  document.addEventListener("click", function (e) {
    var boton = e.target.closest("[data-filtro-ofertas] [data-filtro]");
    if (!boton) return;
    var grupo = boton.closest("[data-filtro-ofertas]");
    var seccion = grupo.parentNode;
    var filtro = boton.getAttribute("data-filtro");
    grupo.querySelectorAll("[data-filtro]").forEach(function (b) {
      b.setAttribute("aria-pressed", b === boton ? "true" : "false");
    });
    var visibles = 0;
    seccion.querySelectorAll("[data-lista-ofertas] .oferta").forEach(function (o) {
      var ver = !filtro || o.getAttribute("data-cultivo") === filtro;
      o.hidden = !ver;
      if (ver) visibles++;
    });
    var vacio = seccion.querySelector("[data-sin-ofertas]");
    if (vacio) vacio.hidden = visibles > 0;
  });

  // ------------------------------- menú: marca la sección de la portada que se ve
  var observador = null;
  function seguirSecciones() {
    if (observador) { observador.disconnect(); observador = null; }
    var enlaces = document.querySelectorAll(".nav-principal a[data-seccion]");
    if (!enlaces.length || !("IntersectionObserver" in window)) return;
    var inicio = document.querySelector(".nav-principal a:not([data-seccion])");
    var secciones = [];
    enlaces.forEach(function (a) {
      var s = document.getElementById(a.getAttribute("data-seccion"));
      if (s) secciones.push(s);
    });
    if (!secciones.length) return;   // no estamos en la portada
    function marcar(id) {
      [inicio].concat(Array.prototype.slice.call(enlaces)).forEach(function (a) {
        if (!a) return;
        var activo = id ? a.getAttribute("data-seccion") === id : a === inicio;
        a.classList.toggle("activo", activo);
        if (activo) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
      });
    }
    observador = new IntersectionObserver(function () {
      // La sección activa es la última cuyo inicio ya pasó el 40 % superior de la pantalla
      var actual = "";
      secciones.forEach(function (s) {
        if (s.getBoundingClientRect().top < window.innerHeight * 0.4) actual = s.id;
      });
      marcar(actual);
    }, { threshold: [0, 0.25, 0.5, 0.75, 1] });
    secciones.forEach(function (s) { observador.observe(s); });
  }
  document.addEventListener("DOMContentLoaded", seguirSecciones);
  document.addEventListener("htmx:afterSettle", seguirSecciones);

  // ------------------------------------------------------- menú del celular
  // Un solo botón abre y cierra el menú. Se cierra con Escape, tocando fuera
  // o al elegir una opción. En escritorio el menú está siempre visible.
  function menuAbierto(abrir, devolverFoco) {
    var cab = document.getElementById("cabecera");
    var boton = cab && cab.querySelector(".btn-menu");
    if (!boton) return;
    cab.classList.toggle("menu-abierto", abrir);
    boton.setAttribute("aria-expanded", abrir ? "true" : "false");
    boton.setAttribute("aria-label", abrir ? "Cerrar menú" : "Abrir menú");
    if (abrir) {
      var primero = cab.querySelector(".nav-principal a");
      if (primero) primero.focus();
    } else if (devolverFoco) {
      boton.focus();
    }
  }
  document.addEventListener("click", function (e) {
    var cab = document.getElementById("cabecera");
    if (!cab) return;
    if (e.target.closest(".btn-menu")) {
      menuAbierto(!cab.classList.contains("menu-abierto"));
      return;
    }
    if (!cab.classList.contains("menu-abierto")) return;
    if (!cab.contains(e.target) || e.target.closest(".nav-principal a")) menuAbierto(false);
  });
  document.addEventListener("keydown", function (e) {
    var cab = document.getElementById("cabecera");
    if (e.key === "Escape" && cab && cab.classList.contains("menu-abierto")) menuAbierto(false, true);
  });

  // Formularios con data-confirmar="¿Pregunta?" (opcional: data-confirmar-detalle,
  // data-confirmar-boton, data-confirmar-peligro). Va antes que el resto de
  // manejadores de submit y que htmx.
  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (!form.dataset || !form.dataset.confirmar) return;
    if (form.dataset.confirmado) { delete form.dataset.confirmado; return; }
    e.preventDefault();
    e.stopImmediatePropagation();
    var submitter = e.submitter;
    confirmar({
      titulo: form.dataset.confirmar,
      detalle: form.dataset.confirmarDetalle,
      boton: form.dataset.confirmarBoton,
      peligro: "confirmarPeligro" in form.dataset,
    }).then(function (ok) {
      if (!ok) return;
      form.dataset.confirmado = "1";
      if (form.requestSubmit) form.requestSubmit(submitter && submitter.form === form ? submitter : undefined);
      else form.submit();
    });
  }, true);

  // ------------------------------------------------------- 1) compresión fotos
  var MAX_LADO = 1600, CALIDAD = 0.75;

  function comprimir(archivo) {
    return new Promise(function (resolver) {
      if (!archivo || !/^image\//.test(archivo.type) || archivo.size < 300 * 1024) return resolver(archivo);
      var img = new Image();
      var url = URL.createObjectURL(archivo);
      img.onload = function () {
        var escala = Math.min(1, MAX_LADO / Math.max(img.width, img.height));
        var canvas = document.createElement("canvas");
        canvas.width = Math.round(img.width * escala);
        canvas.height = Math.round(img.height * escala);
        canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
        URL.revokeObjectURL(url);
        canvas.toBlob(function (blob) {
          if (!blob || blob.size >= archivo.size) return resolver(archivo);
          var nombre = archivo.name.replace(/\.[^.]+$/, "") + ".jpg";
          resolver(new File([blob], nombre, { type: "image/jpeg", lastModified: Date.now() }));
        }, "image/jpeg", CALIDAD);
      };
      img.onerror = function () { URL.revokeObjectURL(url); resolver(archivo); };
      img.src = url;
    });
  }

  var comprimiendo = 0;
  document.addEventListener("change", function (e) {
    var input = e.target;
    if (input.type !== "file" || !input.files || !input.files.length || input.dataset.comprimido) return;
    // Las fotos con vista previa propia (data-fotos-previa) no muestran este aviso.
    var aviso = input.hasAttribute("data-fotos-previa") ? null : input.parentNode.querySelector(".ayuda-foto");
    if (!aviso && !input.hasAttribute("data-fotos-previa")) {
      aviso = document.createElement("div");
      aviso.className = "ayuda ayuda-foto";
      input.parentNode.appendChild(aviso);
    }
    var varias = input.files.length > 1;
    if (aviso) aviso.textContent = varias ? "Preparando fotos…" : "Preparando foto…";
    comprimiendo++;
    // Se comprimen TODAS las fotos elegidas (antes solo quedaba la primera).
    Promise.all(Array.prototype.map.call(input.files, comprimir)).then(function (archivos) {
      try {
        var dt = new DataTransfer();
        archivos.forEach(function (a) { dt.items.add(a); });
        input.dataset.comprimido = "1";
        input.files = dt.files;
        delete input.dataset.comprimido;
      } catch (err) { /* navegador antiguo: se suben los originales */ }
      var kb = Math.round(archivos.reduce(function (t, a) { return t + a.size; }, 0) / 1024);
      if (aviso) aviso.textContent = (varias ? archivos.length + " fotos listas (" : "Foto lista (") + kb + " KB)";
    }).finally(function () { comprimiendo--; });
  });

  // ------------------------------------------------- 2) cola sin conexión (IDB)
  function abrirBD() {
    return new Promise(function (ok, mal) {
      if (!window.indexedDB) return mal(new Error("sin IndexedDB"));
      var req = indexedDB.open("agrovalle", 1);
      req.onupgradeneeded = function () { req.result.createObjectStore("pendientes", { keyPath: "id", autoIncrement: true }); };
      req.onsuccess = function () { ok(req.result); };
      req.onerror = function () { mal(req.error); };
    });
  }
  function tx(modo, fn) {
    return abrirBD().then(function (bd) {
      return new Promise(function (ok, mal) {
        var t = bd.transaction("pendientes", modo);
        var resultado = fn(t.objectStore("pendientes"));
        t.oncomplete = function () { ok(resultado && "result" in resultado ? resultado.result : resultado); };
        t.onerror = function () { mal(t.error); };
      });
    });
  }
  var cola = {
    agregar: function (item) { return tx("readwrite", function (s) { return s.add(item); }); },
    todos: function () { return tx("readonly", function (s) { return s.getAll(); }); },
    borrar: function (id) { return tx("readwrite", function (s) { return s.delete(id); }); },
    guardar: function (item) { return tx("readwrite", function (s) { return s.put(item); }); },
  };

  // Solo se envían los registros del usuario que inició sesión en este teléfono.
  function esMio(item) {
    var yo = document.body.dataset.usuario;
    return !!yo && item.usuario === yo;
  }

  function aFormData(campos) {
    var fd = new FormData();
    campos.forEach(function (par) {
      if (par[0] === "csrfmiddlewaretoken") return; // se usa la cabecera con la cookie vigente
      if (par[1] instanceof Blob) fd.append(par[0], par[1], par[1].name || "foto.jpg");
      else fd.append(par[0], par[1]);
    });
    return fd;
  }

  function enviar(url, campos) {
    return fetch(url, {
      method: "POST",
      body: aFormData(campos),
      credentials: "same-origin",
      headers: { "X-CSRFToken": cookie("csrftoken"), "X-Sin-Conexion": "1" },
    });
  }

  // El servidor responde {"redirigir": url} cuando el envío salió bien (ver
  // RedireccionSinConexionMiddleware) o la página con errores del formulario.
  function interpretar(resp) {
    var tipo = resp.headers.get("Content-Type") || "";
    if (tipo.indexOf("application/json") !== -1) {
      return resp.json().then(function (d) {
        var destino = d.redirigir || "/";
        if (destino.indexOf("/cuentas/entrar/") !== -1) return { ok: false, error: "Debe iniciar sesión de nuevo" };
        return { ok: true, url: destino };
      });
    }
    return resp.text().then(function (html) {
      return { ok: false, html: html, error: resp.status === 403 ? "Sesión vencida" : "Revise los datos" };
    });
  }

  function camposDe(form, submitter) {
    var fd = new FormData(form);
    if (submitter && submitter.name) fd.append(submitter.name, submitter.value);
    var campos = [];
    fd.forEach(function (v, k) {
      if (v instanceof File && !v.size) return; // archivo vacío
      campos.push([k, v]);
    });
    return campos;
  }

  function guardarEnTelefono(form, campos) {
    var item = {
      url: form.getAttribute("action") || location.pathname,
      campos: campos,
      tipo: form.dataset.sinConexion,
      usuario: document.body.dataset.usuario,
      titulo: (document.querySelector("h1") || {}).textContent || "Registro",
      creado: new Date().toISOString(),
    };
    return cola.agregar(item).then(function () {
      var volver = form.dataset.volver;
      form.innerHTML =
        '<div class="aviso alerta" role="status"><strong>Guardado en su teléfono.</strong><br>' +
        "No hay señal ahora. Se enviará solo cuando vuelva la conexión; no cierre sesión mientras tanto.</div>" +
        (volver ? '<a class="btn bloque" href="' + esc(volver) + '">Volver al calendario</a>' : "");
      actualizarEstado();
    });
  }

  // Captura antes que htmx (fase de captura en document).
  document.addEventListener("submit", function (e) {
    var form = e.target;

    // Al salir, borrar páginas y pendientes guardados (otro usuario podría usar el teléfono).
    if (/\/cuentas\/salir\//.test(form.action)) {
      if (window.caches) caches.delete(CACHE_PAGINAS);
      guardarLocal("agv-precarga", "0");
      return;
    }

    if (form.dataset.enviando) { e.preventDefault(); e.stopPropagation(); return; }

    if (!form.dataset.sinConexion || !window.fetch) {
      form.dataset.enviando = "1";
      setTimeout(function () { delete form.dataset.enviando; }, 8000);
      return;
    }

    e.preventDefault();
    e.stopPropagation();
    if (comprimiendo) { avisar("Espere un momento, se está preparando la foto.", "info"); return; }
    if (!form.reportValidity()) return;
    form.dataset.enviando = "1";
    var boton = form.querySelector("[type=submit]");
    var textoBoton = boton && boton.textContent;
    if (boton) { boton.disabled = true; boton.textContent = "Enviando…"; }
    var campos = camposDe(form, e.submitter);
    var url = form.getAttribute("action") || location.pathname;

    var terminar = function () {
      delete form.dataset.enviando;
      if (boton) { boton.disabled = false; boton.textContent = textoBoton; }
    };

    if (navigator.onLine === false) {
      guardarEnTelefono(form, campos).catch(function () { terminar(); avisar("No se pudo guardar en el teléfono.", "error"); });
      return;
    }
    enviar(url, campos).then(function (resp) {
      return interpretar(resp).then(function (r) {
        if (r.ok) { location.href = r.url; return; }
        if (r.html) { // errores del formulario: mostrar el contenido que devolvió el servidor
          var nuevo = new DOMParser().parseFromString(r.html, "text/html").querySelector("main");
          var actual = document.querySelector("main");
          if (nuevo && actual) { actual.innerHTML = nuevo.innerHTML; window.scrollTo(0, 0); }
          else location.reload();
          return;
        }
        terminar();
        avisar(r.error, "error");
      });
    }, function () {
      // La señal se cortó durante el envío.
      return guardarEnTelefono(form, campos).catch(function () { terminar(); });
    });
  }, true);

  var sincronizando = false;
  function sincronizar() {
    if (sincronizando || navigator.onLine === false || !window.indexedDB) return Promise.resolve();
    sincronizando = true;
    var enviados = 0;
    return cola.todos().then(function (items) {
      var cadena = Promise.resolve();
      items.filter(function (i) { return !i.error && esMio(i); }).forEach(function (item) {
        cadena = cadena.then(function () {
          return enviar(item.url, item.campos).then(interpretar).then(function (r) {
            if (r.ok) { enviados++; return cola.borrar(item.id); }
            item.error = r.error;
            return cola.guardar(item);
          });
        });
      });
      return cadena;
    }).catch(function () { /* sin red: se reintenta después */ })
      .then(function () {
        sincronizando = false;
        if (enviados) {
          // Recargar para que la pantalla muestre los datos ya guardados en el servidor.
          try {
            sessionStorage.setItem("agv-enviados", String(enviados));
          } catch (e) {}
          guardarLocal("agv-precarga", "0");
          location.reload();
        } else {
          actualizarEstado();
        }
      });
  }

  // ------------------------------------------------------ aviso de conexión
  var avisoOkHasta = 0;
  function mostrarEstado(clase, html) {
    var caja = document.getElementById("estado-conexion");
    if (!caja) return;
    caja.className = "estado-conexion " + (clase || "");
    caja.innerHTML = html;
    caja.hidden = !html;
  }

  function actualizarEstado() {
    var p = window.indexedDB ? cola.todos() : Promise.resolve([]);
    p.catch(function () { return []; }).then(function (items) {
      items = items.filter(esMio);
      var conError = items.filter(function (i) { return i.error; });
      var esperando = items.length - conError.length;
      if (conError.length) {
        var i = conError[0];
        mostrarEstado("", "⚠️ «" + esc(i.titulo.trim()) + "» no se pudo guardar (" + esc(i.error) + "). " +
          '<a href="' + esc(i.url) + '">Volver a cargarlo</a> <button class="btn chico sec2" data-descartar="' + i.id + '">Descartar</button>');
      } else if (navigator.onLine === false) {
        mostrarEstado("", "📶 Sin señal. Puede ver su calendario y confirmar actividades" +
          (esperando ? " · " + esperando + " esperando para enviarse" : "") + ".");
      } else if (esperando) {
        mostrarEstado("", "📱 " + esperando + " registro" + (esperando > 1 ? "s" : "") + " esperando para enviarse…");
      } else if (Date.now() > avisoOkHasta) {
        mostrarEstado("", "");
      }
    });
  }

  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-descartar]");
    if (!b) return;
    confirmar({
      titulo: "¿Descartar este registro?",
      detalle: "Se borrará del teléfono y no se enviará.",
      boton: "Descartar",
      peligro: true,
    }).then(function (ok) {
      if (ok) cola.borrar(Number(b.dataset.descartar)).then(actualizarEstado);
    });
  });

  window.addEventListener("online", sincronizar);
  window.addEventListener("offline", actualizarEstado);

  // ------------------------------------------- 3) páginas guardadas (productor)
  function precargar() {
    if (document.body.dataset.rol !== "productor" || navigator.onLine === false || !window.caches) return;
    var ultima = Number(leerLocal("agv-precarga") || 0);
    if (Date.now() - ultima < PRECARGA_CADA_MS) return;
    guardarLocal("agv-precarga", String(Date.now()));
    fetch("/mi/sin-conexion/paginas.json", { credentials: "same-origin" })
      .then(function (r) { return r.ok ? r.json() : { urls: [] }; })
      .then(function (datos) {
        // El service worker sigue descargando aunque el usuario cambie de página.
        var sw = navigator.serviceWorker && navigator.serviceWorker.controller;
        if (sw) { sw.postMessage({ tipo: "precargar", urls: datos.urls }); return; }
        return caches.open(CACHE_PAGINAS).then(function (cache) {
          var urls = datos.urls.slice();
          function siguiente() {
            var url = urls.shift();
            if (!url) return Promise.resolve();
            return fetch(url, { credentials: "same-origin" })
              .then(function (r) { if (r.ok && !r.redirected) return cache.put(url, r); })
              .catch(function () {})
              .then(siguiente);
          }
          return Promise.all([siguiente(), siguiente(), siguiente()]); // 3 a la vez
        });
      })
      .catch(function () { guardarLocal("agv-precarga", "0"); });
  }

  // ------------------------------------------------------- 4) notificaciones push
  function claveAUint8(base64) {
    var relleno = "=".repeat((4 - (base64.length % 4)) % 4);
    var crudo = atob((base64 + relleno).replace(/-/g, "+").replace(/_/g, "/"));
    var arr = new Uint8Array(crudo.length);
    for (var i = 0; i < crudo.length; i++) arr[i] = crudo.charCodeAt(i);
    return arr;
  }

  function postJSON(url, datos) {
    return fetch(url, {
      method: "POST", credentials: "same-origin", body: JSON.stringify(datos),
      headers: { "Content-Type": "application/json", "X-CSRFToken": cookie("csrftoken") },
    });
  }

  function iniciarPush() {
    var caja = document.getElementById("push");
    if (!caja || caja.dataset.listo) return;
    caja.dataset.listo = "1";
    var clave = caja.dataset.vapid;
    var estado = document.getElementById("push-estado");
    var boton = document.getElementById("push-boton");
    caja.hidden = false;
    if (!clave) { caja.hidden = true; return; }
    if (!("serviceWorker" in navigator) || !("PushManager" in window)) {
      estado.textContent = "Este navegador no permite avisos. En iPhone: Compartir → «Añadir a pantalla de inicio» y abra la app desde allí.";
      boton.hidden = true;
      return;
    }
    navigator.serviceWorker.ready.then(function (reg) {
      function pintar(sub) {
        if (Notification.permission === "denied") {
          estado.textContent = "Los avisos están bloqueados. Actívelos en los permisos del navegador para este sitio.";
          boton.hidden = true;
        } else if (sub) {
          estado.textContent = "✓ Activados en este teléfono.";
          boton.textContent = "Desactivar";
          boton.className = "btn sec2 chico";
        } else {
          estado.textContent = "Reciba los avisos aunque no tenga la aplicación abierta.";
          boton.textContent = "Activar";
          boton.className = "btn chico";
        }
      }
      reg.pushManager.getSubscription().then(pintar);
      boton.onclick = function () {
        boton.disabled = true;
        reg.pushManager.getSubscription().then(function (sub) {
          if (sub) {
            return postJSON("/avisos/desuscribir/", { endpoint: sub.endpoint })
              .then(function () { return sub.unsubscribe(); })
              .then(function () { pintar(null); });
          }
          return Notification.requestPermission().then(function (permiso) {
            if (permiso !== "granted") { pintar(null); return; }
            return reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: claveAUint8(clave) })
              .then(function (nueva) { return postJSON("/avisos/suscribir/", nueva.toJSON()).then(function () { pintar(nueva); }); });
          });
        }).catch(function () { estado.textContent = "No se pudo cambiar. Intente de nuevo con señal."; })
          .finally(function () { boton.disabled = false; });
      };
    });
  }

  // ------------------------------------------ 5) llevar al dato con problema
  // En todo el sistema: si falta un dato o está mal (lo diga el navegador o el
  // servidor), la página se desplaza hasta ese campo, lo marca y pone el cursor ahí.
  // Cubre también los campos que se ven como tarjetas, chips o botones de foto
  // (inputs ocultos), donde el aviso del navegador no aparece.
  var CAJA_CAMPO = ".campo, .am-campo, fieldset, [data-campo]";
  var ENFOCABLE = "input:not([type=hidden]):not([disabled]), select:not([disabled]), textarea:not([disabled]), button:not([disabled]), [tabindex]";
  var moverSuave = !(window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches);

  function seVe(el) {
    if (!el || !el.getClientRects().length) return false;
    var r = el.getBoundingClientRect();
    return r.width > 2 && r.height > 2 && getComputedStyle(el).visibility !== "hidden";
  }

  function cajaDe(el) {
    return (el.closest && el.closest(CAJA_CAMPO)) || el.parentElement || el;
  }

  // El control al que conviene llevar el cursor: el propio campo si se ve; si
  // no, su etiqueta visible (tarjeta, chip, botón de foto) o lo primero enfocable.
  function controlVisible(el) {
    if (/^(INPUT|SELECT|TEXTAREA|BUTTON)$/.test(el.tagName) && seVe(el)) return el;
    if (el.id) {
      var etiqueta = document.querySelector('label[for="' + el.id + '"]');
      if (seVe(etiqueta)) return etiqueta;
    }
    var envoltura = el.closest && el.closest("label");
    if (seVe(envoltura)) return envoltura;
    var candidatos = cajaDe(el).querySelectorAll(ENFOCABLE);
    for (var i = 0; i < candidatos.length; i++) if (seVe(candidatos[i])) return candidatos[i];
    return cajaDe(el);
  }

  function irAlError(el) {
    if (!el) return;
    var destino = controlVisible(el);
    var caja = cajaDe(el);
    (seVe(caja) ? caja : destino).scrollIntoView({ block: "center", behavior: moverSuave ? "smooth" : "auto" });
    // Enfocar el campo real si se puede (el lector de pantalla lee su error);
    // si está oculto, enfocar lo visible que lo representa.
    var aEnfocar = /^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName) && el.type !== "file" ? el : destino;
    if (!aEnfocar.matches(ENFOCABLE)) aEnfocar.setAttribute("tabindex", "-1");
    try { aEnfocar.focus({ preventScroll: true }); } catch (e) { aEnfocar.focus(); }
    caja.classList.remove("campo-senalado");
    void caja.offsetWidth; // reinicia la animación si se repite
    caja.classList.add("campo-senalado");
    setTimeout(function () { caja.classList.remove("campo-senalado"); }, 1800);
  }

  // Errores que vienen del servidor al volver a mostrar el formulario.
  function llevarAlErrorDelServidor() {
    var main = document.querySelector("main") || document.body;
    var primero = main.querySelector('[aria-invalid="true"], .err, .errorlist');
    if (primero) {
      if (!/^(INPUT|SELECT|TEXTAREA)$/.test(primero.tagName)) {
        var campo = cajaDe(primero).querySelector('[aria-invalid="true"], input:not([type=hidden]), select, textarea');
        if (campo) primero = campo;
      }
      setTimeout(function () { irAlError(primero); }, 60);
      return;
    }
    // Errores generales del formulario (sin campo concreto): mostrar el aviso.
    var general = main.querySelector('form .aviso.error, .aviso.error[role="alert"]');
    if (general && !general.closest(".avisos-pagina")) {
      setTimeout(function () {
        general.setAttribute("tabindex", "-1");
        general.scrollIntoView({ block: "center", behavior: moverSuave ? "smooth" : "auto" });
        try { general.focus({ preventScroll: true }); } catch (e) {}
      }, 60);
    }
  }

  // Enlaces del resumen "Revise los datos marcados".
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("[data-ir-a-error]");
    if (!a) return;
    var campo = document.getElementById(a.getAttribute("href").slice(1));
    if (!campo) return;
    e.preventDefault();
    irAlError(campo);
  });

  // Validación del navegador (dato obligatorio vacío, formato incorrecto...).
  function textoValidacion(el) {
    var v = el.validity;
    if (v.valueMissing) {
      if (el.type === "radio") return "Elija una opción.";
      if (el.type === "checkbox") return el.name && el.form && el.form.querySelectorAll('[name="' + el.name + '"]').length > 1 ? "Marque al menos una opción." : "Marque esta casilla para continuar.";
      if (el.type === "file") return "Adjunte el archivo.";
      if (el.tagName === "SELECT") return "Elija una opción de la lista.";
      return "Este dato es obligatorio.";
    }
    if (v.tooShort) return "Escriba al menos " + el.minLength + " caracteres (lleva " + el.value.length + ").";
    if (v.tooLong) return "Escriba como máximo " + el.maxLength + " caracteres.";
    if (v.rangeUnderflow) return "El valor mínimo es " + el.min + ".";
    if (v.rangeOverflow) return "El valor máximo es " + el.max + ".";
    if (v.stepMismatch) return el.type === "number" ? "Revise los decimales del número." : el.validationMessage;
    if (v.badInput) return el.type === "number" ? "Escriba solo números." : "Revise el dato escrito.";
    if (v.typeMismatch) return el.type === "email" ? "Escriba un correo válido (ej.: nombre@correo.com)." : el.validationMessage;
    return el.validationMessage || "Revise este dato.";
  }

  function marcarErrorCliente(el, texto) {
    var grupo = el.type === "radio" && el.form ? el.form.querySelectorAll('input[type=radio][name="' + el.name + '"]') : [el];
    Array.prototype.forEach.call(grupo, function (g) { g.setAttribute("aria-invalid", "true"); });
    var caja = cajaDe(el);
    var err = caja.querySelector("[data-err-cliente]");
    if (!err) {
      err = document.createElement("div");
      err.className = "err";
      err.setAttribute("data-err-cliente", "");
      err.setAttribute("role", "alert");
      err.id = (el.id || el.name || "campo") + "_err_cliente";
      caja.appendChild(err);
    }
    err.innerHTML = "<p>" + esc(texto) + "</p>";
    el.setAttribute("aria-describedby", ((el.getAttribute("aria-describedby") || "").replace(err.id, "") + " " + err.id).trim());
  }

  var primerInvalido = null;
  document.addEventListener("invalid", function (e) {
    var el = e.target;
    if (!el || !el.validity) return;
    e.preventDefault(); // el globo del navegador no aparece en campos ocultos; se muestra el propio
    marcarErrorCliente(el, textoValidacion(el));
    if (!primerInvalido) {
      primerInvalido = el;
      setTimeout(function () { irAlError(primerInvalido); primerInvalido = null; }, 0);
    }
  }, true);

  // Al corregir el dato, se quita la marca.
  function alCorregir(e) {
    var el = e.target;
    if (!el || !el.validity || el.getAttribute("aria-invalid") !== "true") return;
    if (!el.checkValidity || !el.validity.valid) return;
    var grupo = el.type === "radio" && el.form ? el.form.querySelectorAll('input[type=radio][name="' + el.name + '"]') : [el];
    Array.prototype.forEach.call(grupo, function (g) { g.removeAttribute("aria-invalid"); });
    var caja = cajaDe(el);
    caja.querySelectorAll("[data-err-cliente]").forEach(function (n) { n.remove(); });
    caja.classList.remove("con-error");
    caja.querySelectorAll(".err").forEach(function (n) { n.classList.add("err-corregido"); });
  }
  document.addEventListener("input", alCorregir);
  document.addEventListener("change", alCorregir);

  // ----------------------------------------------------------------- arranque
  function avisarEnviados() {
    var n = 0;
    try { n = Number(sessionStorage.getItem("agv-enviados") || 0); sessionStorage.removeItem("agv-enviados"); } catch (e) {}
    if (!n) return false;
    mostrarEstado("ok", n === 1
      ? "✓ Se envió el registro que estaba guardado en el teléfono."
      : "✓ Se enviaron los " + n + " registros que estaban guardados en el teléfono.");
    avisoOkHasta = Date.now() + 6000;
    setTimeout(actualizarEstado, 6100);
    return true;
  }

  function iniciarPagina() {
    if (!avisarEnviados()) actualizarEstado();
    llevarAlErrorDelServidor();
    iniciarPush();
    precargar();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciarPagina);
  else iniciarPagina();
  document.addEventListener("htmx:afterSettle", iniciarPagina);

  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(function () {});
  window.addEventListener("load", sincronizar);
})();

// ---------------------------------------------------------- botón "Volver"
// Recuerda las pantallas por las que pasó la persona (en esta pestaña) para que
// "Volver" regrese a la anterior, sin importar desde dónde entró. Si llegó
// directo (enlace guardado, pestaña nueva), usa el destino fijo del enlace.
// Al guardar un formulario no se vuelve al formulario, sino a la pantalla de antes.
(function () {
  "use strict";
  var CLAVE = "agro-ruta", CLAVE_POST = "agro-post", MAX = 30;
  function leer() { try { return JSON.parse(sessionStorage.getItem(CLAVE)) || []; } catch (e) { return []; } }
  function guardar(r) { try { sessionStorage.setItem(CLAVE, JSON.stringify(r.slice(-MAX))); } catch (e) {} }
  function aqui() { return location.pathname + location.search; }

  function registrar() {
    var r = leer(), url = aqui(), envio = null;
    try { envio = sessionStorage.getItem(CLAVE_POST); sessionStorage.removeItem(CLAVE_POST); } catch (e) {}
    // Después de enviar un formulario: si la página cambió, se olvida el formulario.
    if (envio && r.length && r[r.length - 1] === envio && envio !== url) r.pop();
    if (r[r.length - 1] === url) { guardar(r); return; }          // recargó la misma página
    if (r[r.length - 2] === url) { r.pop(); guardar(r); return; } // fue hacia atrás
    r.push(url); guardar(r);
  }

  document.addEventListener("submit", function (e) {
    var f = e.target;
    if (f && (f.method || "").toLowerCase() === "post") {
      try { sessionStorage.setItem(CLAVE_POST, aqui()); } catch (err) {}
    }
  }, true);

  document.addEventListener("click", function (e) {
    var a = e.target.closest(".volver a");
    // data-volver-fijo: va siempre a su enlace (p. ej. páginas del menú), no a la página anterior
    if (a && a.hasAttribute("data-volver-fijo")) return;
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
    var r = leer(), url = aqui();
    if (r[r.length - 1] !== url) return; // sin historial confiable: usa el enlace
    var destino = r[r.length - 2];
    if (!destino) return;
    e.preventDefault();
    r.pop(); guardar(r);
    location.href = destino;
  });

  var ultima = null;
  function alCambiar() {
    if (aqui() !== ultima) { ultima = aqui(); registrar(); return; }
    // Formulario enviado sin cambiar de página (htmx mostró errores): nada que olvidar.
    try { sessionStorage.removeItem(CLAVE_POST); } catch (e) {}
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", alCambiar);
  else alCambiar();
  document.addEventListener("htmx:afterSettle", alCambiar);
  document.addEventListener("htmx:historyRestore", alCambiar);
  window.addEventListener("pageshow", function (e) { if (e.persisted) { ultima = null; alCambiar(); } });

  // ------------------------------------- lugar en cascada (registro, ofertas, pedidos)
  // <select data-lugar>: cada opción trae data-dep / data-prov / data-mun / data-com.
  // Se oculta y en su lugar se muestran cuatro listas; al elegir la comunidad se
  // copia el valor a la lista original (que es la que se envía). Sin JS se usa la original.
  var NIVELES = [["dep", "Departamento"], ["prov", "Provincia"], ["mun", "Municipio"], ["com", "Comunidad"]];
  function iniciarLugares() {
    document.querySelectorAll("select[data-lugar]:not([data-lugar-listo])").forEach(function (orig) {
      orig.setAttribute("data-lugar-listo", "");
      var opciones = Array.prototype.filter.call(orig.options, function (o) { return o.value && o.dataset.dep; });
      if (!opciones.length) return;
      var caja = document.createElement("div");
      caja.className = "lugar-cascada";
      var listas = NIVELES.map(function (n) {
        var etiqueta = document.createElement("label");
        etiqueta.textContent = n[1];
        var lista = document.createElement("select");
        lista.setAttribute("aria-label", n[1]);
        etiqueta.appendChild(lista);
        caja.appendChild(etiqueta);
        return lista;
      });
      var elegido = document.createElement("p");
      elegido.className = "lugar-elegido";
      elegido.setAttribute("aria-live", "polite");
      orig.hidden = true;
      if (orig.required) {
        orig.required = false;
        listas.forEach(function (l) { l.required = true; });
      }
      orig.parentNode.insertBefore(caja, orig);
      caja.parentNode.insertBefore(elegido, orig);
      var etiquetaOrig = orig.id && document.querySelector('label[for="' + orig.id + '"]');
      if (etiquetaOrig) etiquetaOrig.removeAttribute("for");

      function coincide(o, nivel) {
        for (var i = 0; i < nivel; i++) {
          if (o.dataset[NIVELES[i][0]] !== listas[i].value) return false;
        }
        return true;
      }
      function llenar(nivel, preferido) {
        var lista = listas[nivel], clave = NIVELES[nivel][0], vistos = [];
        lista.innerHTML = "";
        opciones.forEach(function (o) {
          if (!coincide(o, nivel)) return;
          var valor = nivel === 3 ? o.value : o.dataset[clave];
          if (vistos.indexOf(valor) !== -1) return;
          vistos.push(valor);
          var op = document.createElement("option");
          op.value = valor;
          op.textContent = o.dataset[clave];
          lista.appendChild(op);
        });
        if (nivel < 3 && vistos.length > 1) {
          var vacia = document.createElement("option");
          vacia.value = "";
          vacia.textContent = "Elija…";
          lista.insertBefore(vacia, lista.firstChild);
        }
        if (preferido != null && vistos.indexOf(preferido) !== -1) lista.value = preferido;
        else if (nivel === 3 && vistos.length > 1 && !lista.querySelector('option[value=""]')) {
          var elija = document.createElement("option");
          elija.value = "";
          elija.textContent = "Elija…";
          lista.insertBefore(elija, lista.firstChild);
          lista.value = "";
        } else if (vistos.length === 1) lista.value = vistos[0];
        else lista.value = "";
        lista.disabled = !vistos.length;
        lista.parentNode.classList.toggle("lugar-uno", vistos.length === 1);
      }
      function actualizar(desde, actual) {
        for (var n = desde; n < 4; n++) llenar(n, actual && actual.dataset[NIVELES[n][0]] && (n === 3 ? actual.value : actual.dataset[NIVELES[n][0]]));
        orig.value = listas[3].value;
        var sel = orig.options[orig.selectedIndex];
        elegido.textContent = "";
        if (listas[3].value && sel && sel.dataset.dep) {
          elegido.insertAdjacentHTML("afterbegin", '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/></svg>');
          var partes = [sel.dataset.com, sel.dataset.mun, sel.dataset.prov === sel.dataset.mun ? "" : "Prov. " + sel.dataset.prov, sel.dataset.dep];
          elegido.appendChild(document.createTextNode(partes.filter(function (p, i, a) { return p && a.indexOf(p) === i; }).join(", ")));
        }
      }
      listas.forEach(function (lista, i) {
        lista.addEventListener("change", function () { actualizar(i + 1, null); });
      });
      var inicial = orig.options[orig.selectedIndex];
      actualizar(0, inicial && inicial.value ? inicial : null);
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciarLugares);
  else iniciarLugares();
  document.addEventListener("htmx:afterSettle", iniciarLugares);
})();

/* Notificaciones: la campana abre una ventana flotante con los avisos vigentes. */
(function () {
  "use strict";
  function panel() { return document.getElementById("avisos-panel"); }
  function galleta(n) {
    var m = document.cookie.match(new RegExp("(?:^|; )" + n + "=([^;]*)"));
    return m ? decodeURIComponent(m[1]) : "";
  }
  function cargar(p) {
    p.innerHTML = '<p class="avp-vacio">Cargando…</p>';
    return fetch(p.dataset.url, { credentials: "same-origin" })
      .then(function (r) { return r.text(); })
      .then(function (html) { p.innerHTML = html; })
      .catch(function () { p.innerHTML = '<p class="avp-vacio">No se pudieron cargar las notificaciones.</p>'; });
  }
  function cerrar() {
    var p = panel();
    if (!p || p.hidden) return;
    p.hidden = true;
    document.querySelectorAll("[data-avisos-abrir]").forEach(function (b) { b.setAttribute("aria-expanded", "false"); });
  }
  function abrir(boton) {
    var p = panel();
    if (!p) return false;
    var r = boton.getBoundingClientRect();
    p.style.top = Math.round(r.bottom + 8) + "px";
    p.style.right = Math.max(8, Math.round(window.innerWidth - r.right - 8)) + "px";
    p.hidden = false;
    boton.setAttribute("aria-expanded", "true");
    cargar(p);
    return true;
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-avisos-abrir]");
    var p = panel();
    if (b) {
      e.preventDefault();
      if (p && !p.hidden) cerrar(); else if (!abrir(b)) location.href = b.href;
      return;
    }
    var leer = e.target.closest && e.target.closest("[data-avisos-leer]");
    if (leer && p) {
      leer.disabled = true;
      fetch(p.dataset.leer, {
        method: "POST", credentials: "same-origin",
        headers: { "X-CSRFToken": galleta("csrftoken"), "X-Avisos-Panel": "1" }
      }).then(function () {
        document.querySelectorAll("[data-avisos-abrir] .admin-badge, [data-avisos-abrir] .contador").forEach(function (x) { x.remove(); });
        cargar(p);
      });
      return;
    }
    if (p && !p.hidden && !p.contains(e.target)) cerrar();
    if (p && !p.hidden && e.target.closest(".avp-item, .avp-pie")) cerrar();
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") cerrar(); });
  window.addEventListener("resize", cerrar);
  document.addEventListener("htmx:beforeRequest", cerrar);
})();

/* Gastos de una actividad: «Agregar gasto», quitar filas y sumar el total. */
(function () {
  "use strict";
  function num(v) { var n = parseFloat(String(v || "").replace(",", ".")); return isNaN(n) ? 0 : n; }
  function fmt(n) { return n.toLocaleString("es-BO", { maximumFractionDigits: 2 }); }
  function sumar(caja) {
    var total = 0;
    caja.querySelectorAll(".gx-filas .gx-fila").forEach(function (f) {
      var cant = f.querySelector("[name=gasto_cantidad]").value;
      var sub = (cant.trim() === "" ? 1 : num(cant)) * num(f.querySelector("[name=gasto_costo]").value);
      total += sub;
      f.querySelector("[data-gastos-sub]").textContent = fmt(sub) + " Bs";
    });
    var t = caja.querySelector("[data-gastos-total]");
    if (t) t.textContent = fmt(total);
    var n = caja.querySelectorAll(".gx-filas .gx-fila").length;
    // Botones "Gastos de esta tarea" de la página: muestran el total.
    document.querySelectorAll("[data-gastos-resumen]").forEach(function (r) {
      r.textContent = n ? fmt(total) + " Bs" : "Agregar";
    });
    var vacio = caja.querySelector("[data-gastos-vacio]");
    var hay = !!caja.querySelector(".gx-filas .gx-fila");
    if (vacio) vacio.hidden = hay;
    caja.classList.toggle("con-filas", hay);
  }
  function iniciar() { document.querySelectorAll("[data-gastos]").forEach(sumar); }
  document.addEventListener("click", function (e) {
    var add = e.target.closest && e.target.closest("[data-gastos-agregar]");
    if (add) {
      var caja = add.closest("[data-gastos]");
      var molde = caja.querySelector("template[data-gastos-molde]");
      var fila = molde.content.firstElementChild.cloneNode(true);
      caja.querySelector("[data-gastos-filas]").appendChild(fila);
      fila.querySelector("[name=gasto_concepto]").focus();
      sumar(caja);
      return;
    }
    // Botones rápidos: llenan una fila vacía (o crean una) y llevan al costo.
    var sug = e.target.closest && e.target.closest("[data-gastos-sug]");
    if (sug) {
      var cj = sug.closest("[data-gastos]");
      var libre = null;
      cj.querySelectorAll(".gx-filas .gx-fila").forEach(function (f) {
        if (!libre && !f.querySelector("[name=gasto_concepto]").value.trim()) libre = f;
      });
      if (!libre) {
        libre = cj.querySelector("template[data-gastos-molde]").content.firstElementChild.cloneNode(true);
        cj.querySelector("[data-gastos-filas]").appendChild(libre);
      }
      libre.querySelector("[name=gasto_concepto]").value = sug.getAttribute("data-gastos-sug");
      libre.querySelector("[name=gasto_costo]").focus();
      sumar(cj);
      return;
    }
    var quitar = e.target.closest && e.target.closest("[data-gastos-quitar]");
    if (quitar) {
      var c = quitar.closest("[data-gastos]");
      quitar.closest(".gx-fila").remove();
      sumar(c);
    }
  });
  document.addEventListener("input", function (e) {
    // Cantidad y costo: solo números, con un punto o coma decimal.
    if (e.target.matches && e.target.matches("[data-gastos-numero]")) {
      var v = e.target.value.replace(/[^0-9.,]/g, "");
      var i = v.search(/[.,]/);
      if (i >= 0) v = v.slice(0, i + 1) + v.slice(i + 1).replace(/[.,]/g, "");
      if (v !== e.target.value) e.target.value = v;
    }
    var caja = e.target.closest && e.target.closest("[data-gastos]");
    if (caja) sumar(caja);
  });
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar);
  else iniciar();
  document.addEventListener("htmx:afterSettle", iniciar);

  // ------------------------------------------- 6) campos que solo llevan números
  // Cantidades, precios, superficies y celulares: no dejan escribir letras.
  // number/decimal → cifras y un punto o coma; numeric → solo cifras; tel → cifras, espacio, + - ( ).
  // Un campo con data-acepta-letras (p. ej. «Celular o usuario») queda libre.
  // El servidor vuelve a revisar todo; esto solo evita el error al escribir.
  var CAMPO_NUMERO = "input[type=number], input[inputmode=decimal], input[inputmode=numeric], input[inputmode=tel]";
  function permitidos(el) {
    var modo = el.getAttribute("inputmode") || "";
    if (modo === "tel") return /[^0-9 +\-().]/g;
    if (modo === "numeric") return /[^0-9]/g;
    return /[^0-9.,]/g;
  }
  function campoNumero(el) {
    return el && el.matches && el.matches(CAMPO_NUMERO) && !el.hasAttribute("data-acepta-letras");
  }
  document.addEventListener("beforeinput", function (e) {
    var el = e.target;
    if (!campoNumero(el) || !e.data) return;
    var malo = permitidos(el);
    if (malo.test(e.data)) {
      e.preventDefault();
      // Al pegar «80 Bs» o similar se quedan solo las cifras.
      var limpio = e.data.replace(permitidos(el), "");
      if (limpio && document.execCommand) document.execCommand("insertText", false, limpio);
      el.classList.remove("solo-numeros-aviso");
      void el.offsetWidth; // reinicia la animación
      el.classList.add("solo-numeros-aviso");
    }
  }, true);
  document.addEventListener("animationend", function (e) {
    if (e.target.classList && e.target.classList.contains("solo-numeros-aviso")) e.target.classList.remove("solo-numeros-aviso");
  }, true);
  // Respaldo (pegar, autocompletar, teclados que no avisan antes): se quitan las letras.
  document.addEventListener("input", function (e) {
    var el = e.target;
    if (!campoNumero(el) || el.type === "number") return;
    var limpio = el.value.replace(permitidos(el), "");
    if (limpio !== el.value) {
      var pos = el.selectionStart - (el.value.length - limpio.length);
      el.value = limpio;
      try { el.setSelectionRange(pos, pos); } catch (err) {}
    }
  }, true);
})();

/* «Agregar gasto» suelto (página de gastos y ventana del cultivo):
   botones rápidos debajo de «¿En qué gastó?», tipo elegido solo y total en vivo. */
(function () {
  "use strict";
  function num(v) { var n = parseFloat(String(v || "").replace(",", ".")); return isNaN(n) ? 0 : n; }
  function sinAcentos(t) { return String(t).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); }
  function preparar(f) {
    if (f._gastoListo) return; f._gastoListo = true;
    var chips = f.querySelector("[data-gasto-chips]");
    var campo = f.elements.concepto && f.elements.concepto.closest(".campo");
    if (chips && campo) campo.appendChild(chips);
    var claves = {}; try { claves = JSON.parse(f.getAttribute("data-claves") || "{}"); } catch (e) {}
    var tipo = f.elements.tipo, tocado = false;
    if (tipo) tipo.addEventListener("change", function () { tocado = true; });
    function sumar() {
      var out = f.querySelector("[data-gc-total]");
      if (out) out.textContent = (num(f.elements.cantidad.value) * num(f.elements.costo_unitario.value)).toLocaleString("es-BO", { maximumFractionDigits: 2 }) + " Bs";
    }
    function elegirTipo() {
      if (tocado || !tipo) return;
      var t = sinAcentos(f.elements.concepto.value), elegido = "otro";
      Object.keys(claves).some(function (k) {
        if (claves[k].some(function (c) { return t.indexOf(c) !== -1; })) { elegido = k; return true; }
        return false;
      });
      tipo.value = elegido;
    }
    f.addEventListener("input", function (e) {
      if (e.target === f.elements.cantidad || e.target === f.elements.costo_unitario) {
        var v = e.target.value.replace(/[^0-9.,]/g, "");
        if (v !== e.target.value) e.target.value = v;
      }
      if (e.target === f.elements.concepto) elegirTipo();
      sumar();
    });
    f.addEventListener("click", function (e) {
      var b = e.target.closest && e.target.closest("[data-gasto-chip]");
      if (!b) return;
      f.elements.concepto.value = b.getAttribute("data-gasto-chip");
      elegirTipo();
      f.querySelectorAll("[data-gasto-chip]").forEach(function (x) { x.classList.toggle("activo", x === b); });
      f.elements.costo_unitario.focus();
    });
    sumar();
  }
  function iniciar() { document.querySelectorAll("form[data-gasto-suelto]").forEach(preparar); }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar);
  else iniciar();
})();

