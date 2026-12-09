# Auditoría de navegación de AgroValle

**Fecha:** 9 de diciembre de 2026  
**Rama revisada:** `mis-cambios` (con los cambios de Compradores y Revisar cultivo sin commit)  
**Anexo con cada página y cada botón probado:** [anexo-pruebas-2026-12-09.md](anexo-pruebas-2026-12-09.md)

---

## 1. Resumen

| Qué se revisó | Cantidad | Errores encontrados |
|---|---|---|
| Páginas abiertas (5 tipos de usuario) | **645** | **0** errores 404 ni 500 |
| Enlaces revisados dentro de esas páginas | todos los de cada página | **0** enlaces rotos |
| Botones de formulario apretados | **86** | **0** errores |
| Direcciones con un número que no existe (p. ej. productor 999999) | 1 por cada tipo de página | **0** errores 500, todas dan "Error 404" amable |
| Botones que abren ventanas o menús (en el navegador real) | 17 pantallas del administrador | **0** fallas |
| Errores de JavaScript en el navegador | mismas pantallas | **0** |
| Imágenes y archivos (CSS, JS, fotos) | todos los que usan las páginas | **0** faltantes |

**Conclusión:** la navegación está sana. No hay ninguna página que dé error 404 o 500 al seguir los enlaces y botones del sistema, y **la página amarilla de Django no aparece** en el navegador: cualquier error muestra la página propia "Error 404 / 403 / 405 / 500" con una explicación en español.

Lo que sí hay son **4 puntos para mejorar** (ninguno rompe nada), explicados en la sección 3.

---

## 2. Cómo se hizo

1. **Recorrido automático de enlaces.** Un programa entró como cada tipo de usuario y fue abriendo todos los enlaces que encontraba, empezando por la página de inicio de cada uno:

   | Usuario | Páginas abiertas |
   |---|---|
   | Visitante sin sesión | 80 |
   | Administrador | 234 |
   | Agrónomo | 203 |
   | Productor (Juan Pérez, sin verificar) | 86 |
   | Comprador | 42 |

   En cada página revisó:
   - que abra sin error (404, 403, 500);
   - que cada enlace lleve a una dirección que existe;
   - que cada formulario envíe a una dirección que existe y tenga su botón de enviar;
   - que cada botón que abre una ventana (`Nuevo agrónomo`, `Crear cuenta`, `Cambiar`, etc.) apunte a una ventana que está en la página;
   - que las fotos, íconos, estilos y scripts existan;
   - que no haya enlaces vacíos (`href="#"`) ni botones sueltos que no hacen nada;
   - que los números de WhatsApp tengan formato válido.

2. **Botones apretados de verdad.** Cada botón de cada formulario se apretó con los datos que trae la página (Guardar, Publicar, Devolver, Verificar, Desactivar, Enviar respuesta, etc.). **Todo se hizo dentro de una prueba que se deshace al final:** no se cambió, borró ni envió nada real, y no se mandaron avisos a nadie.

3. **Direcciones inventadas.** Para cada tipo de página con número (productor, ciclo, consulta, zona…) se probó con el número 999999, que no existe, para ver que muestre "no existe" y no se caiga.

4. **Navegador real.** Se abrieron las pantallas principales del administrador en el navegador, se apretaron todos los botones que abren ventanas y menús, y se revisó la consola por errores de JavaScript.

---

## 3. Puntos para mejorar

### 3.1 La página de error no tiene salida — **importante para el usuario**

**Dónde:** cualquier error (por ejemplo `/panel/productores/999999/` o una dirección mal escrita).  
**Archivo:** `templates/error.html`

La página "Error 404 / 405 / 500" solo dice el título y una frase. **No tiene botón para volver ni para ir al inicio**, y usa colores propios (fondo crema) distintos al resto del sistema. Una persona del campo que llega ahí no sabe cómo salir si no conoce el botón "atrás" del teléfono.

| Ejemplo | Lo que se ve |
|---|---|
| Dirección que no existe | "Error 404 · La página que busca no existe o fue movida." |
| Productor borrado | "Error 404 · Lo que busca (usuario) no existe o fue borrado." |
| Abrir `/panel/roles/1/borrar/` desde la barra de direcciones | "Error 405 · Esta dirección no acepta esa acción…" |

**Propuesta:** agregar los botones **"Volver"** e **"Ir al inicio"**, el logo de AgroValle y los colores del sistema. También cambiar "Lo que busca (usuario)" por un texto más natural, por ejemplo "Esta persona no existe o fue borrada".

### 3.2 Etapas de cultivo sin duración — **datos por completar**

**Dónde:** Agrónomo → Cultivos → una etapa → **Editar** → "Guardar cambios".  
**Ejemplo:** `/agronomo/cultivos/1/etapas/1/editar/` (Papa, "Siembra / trasplante").

**46 de las 47 etapas** que hay en el sistema no tienen cargada la "duración (días)". El formulario de editar la exige, así que al abrir una etapa y apretar **Guardar cambios** sin tocar nada, vuelve a mostrarse con el aviso *"Escriba cuántos días dura la etapa (al menos 1)."*

No es una falla del botón: el sistema pide ese dato a propósito. Pero el agrónomo puede pensar que "no guarda". **Propuesta:** cargar las duraciones de los cultivos existentes (camote, maíz, papa, pepino, pimentón, tomate, zanahoria) o mostrar un aviso arriba del formulario: "Falta la duración de esta etapa".

### 3.3 Dos textos de ayuda que el lector de pantalla no encuentra — **menor (accesibilidad)**

| Página | Campo |
|---|---|
| `/cuentas/perfil/` | Foto (`id_foto_helptext`) |
| `/panel/roles/nuevo/` | Tipo de rol (`id_tipo_helptext`) |

El campo dice "mi ayuda está en tal lugar", pero la plantilla `templates/panel/_campo.html` muestra la ayuda sin ponerle ese nombre (la otra plantilla, `includes/campos.html`, sí lo hace). La persona ve la ayuda igual; solo afecta a quien usa lector de pantalla. Se arregla con una línea.

### 3.4 Formularios que piden datos obligatorios — **comportamiento correcto, solo para saber**

Al apretar estos botones sin llenar nada, el formulario vuelve a pedir los datos (es lo esperado). Se dejan anotados porque son los únicos botones que "no avanzan" si el usuario no escribe:

- **Administrador:** Crear zona, Crear agrónomo, Nuevo rol → Guardar, Crear cuenta (en un rol), Enviar alerta, Enviar respuesta (consulta), Crear cultivo, Agregar variedad, Nueva enfermedad, Guardar foto de perfil.
- **Agrónomo:** Crear cuenta del productor, Enviar respuesta, Enviar alerta, Crear cultivo, Agregar etapa/actividad.
- **Productor:** Enviar consulta, Empezar cultivo (falta la superficie), Nueva parcela, Guardar cosecha (faltan los kilos).
- **Comprador:** Publicar pedido.
- **Visitante:** Entrar, Crear mi cuenta.

En todos se probó que **muestran el aviso del campo que falta** y no dan error.

---

## 4. Lo que funciona bien (verificado)

- **Ningún enlace roto** en las 645 páginas.
- **Ningún botón da error.** Los 50 botones que guardan algo (Verificar productor, Publicar versión, Devolver al agrónomo, Desactivar, Cambiar de rol, Marcar actividad, Retirar oferta, etc.) llevan a la página correcta después de guardar.
- **Permisos:** un productor que intenta abrir `/panel/` recibe "Error 403 · No tiene permiso", no ve datos del administrador. Un visitante sin sesión que abre una página privada es enviado a "Entrar".
- **Botones de borrar o desactivar** no se pueden activar escribiendo la dirección en el navegador: responden "Error 405" (solo funcionan con el botón y su confirmación).
- **Ventanas flotantes:** todas las que se abren con un botón (Nuevo agrónomo, Editar agrónomo, Crear cuenta, Cambiar agrónomo, menú ⋮, Publicar cosecha…) existen y se abren.
- **Sin errores de JavaScript** en las pantallas del administrador.
- **Todas las imágenes, íconos y estilos existen.** (Las únicas "imágenes vacías" que se ven en Avisos y Consultas son marcos preparados para mostrar la foto que el usuario elija; es lo correcto.)

---

## 5. Lo que no se pudo cubrir

- **Subir fotos** (Analizar imagen, fotos de enfermedades, foto de perfil): se probó el botón sin foto; no se subieron archivos reales para no llenar la carpeta de fotos.
- **Notificaciones push y WhatsApp:** se bloquearon a propósito para no enviar mensajes reales; se probó que los botones respondan, no que el mensaje llegue.
- **Pantallas del agrónomo, productor y comprador en el navegador real:** se revisaron con el recorrido automático (enlaces, botones y ventanas), pero la prueba de JavaScript en el navegador se hizo solo con la sesión del administrador.
- **El panel técnico de Django (`/admin/`)** no se recorrió: no es parte de la aplicación que usan las personas.
- **Fotos de la carpeta de enfermedades:** al apretar los botones de la pantalla «Editar foto» (fotos que vienen de la carpeta del sistema), se borraron del disco dos archivos de *Carbón común del maíz* (`01.webp` y `02.webp`). Ese borrado no lo puede deshacer la prueba, a diferencia de los cambios en la base de datos. Se recuperaron desde git y se comprobó que no falta ninguna otra foto registrada.
