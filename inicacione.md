# Sistema Agropecuario Vallegrande – Especificación v2

Sostenido por: Universidad – Carrera de Agropecuaria.
Desarrollo: Claude + equipo de desarrollo de la universidad.

## Decisiones tomadas
| Tema | Decisión |
|---|---|
| Cultivos | Papa, maíz, pepino, zanahoria, pimentón, tomate |
| Tecnología | Python / Django + PostgreSQL |
| Registro de productores | Autoregistro o registro por el agrónomo en campo; el admin verifica |
| Avisos | Solo notificaciones en la app (push de la PWA + bandeja interna) |
| Idioma | Solo español |
| Comprador | Registro simple (nombre, teléfono) para ver el contacto del productor |
| Alojamiento | VPS en la nube (5–10 USD/mes) |
| Comercialización | Solo conecta productor y comprador (WhatsApp); sin pagos ni entregas |

## Cultivos y forma de inicio
| Cultivo | Inicio del ciclo |
|---|---|
| Papa | Siembra directa (tubérculo-semilla) |
| Maíz | Siembra directa |
| Pepino | Siembra directa |
| Zanahoria | Siembra directa |
| Pimentón | Trasplante (plantín comprado o almácigo propio) |
| Tomate | Trasplante (plantín comprado o almácigo propio) |

## Etapas base (configurables por cultivo)
1. Siembra / trasplante (incluye fertilización de fondo)
2. Emergencia y establecimiento
3. Labores culturales (aporque, raleo, deshierbe, tutorado según cultivo)
4. Riego y fertilización
5. Control fitosanitario
6. Cosecha
7. Poscosecha (selección, clasificación, almacenamiento)

## Página pública (sin iniciar sesión)
- Ficha de cada cultivo con contenido aprobado por el administrador.
- Ofertas disponibles (sin teléfono del productor hasta que el comprador se registre).
- Iniciar sesión / registrarse (productor o comprador).

## Roles
### Administrador
- Crear, activar y desactivar agrónomos.
- Revisar y publicar el contenido de los agrónomos.
- Catálogo base: cultivos, variedades, comunidades, zonas.
- Asignar agrónomos a productores (por zona).
- Verificar productores antes de que puedan vender.
- Moderar publicaciones de venta.
- Panel de reportes: productores, cultivos, superficie, cosechas estimadas por mes y zona.
- Avisos masivos (helada, plaga, ferias).
- Precios de referencia del mercado.

### Agrónomo
- Cargar cultivos, etapas y actividades (días relativos, insumos y dosis, fotos, recomendaciones).
- Enviar contenido a revisión del admin.
- Registrar productores en campo.
- Versiones: cada ciclo iniciado guarda una copia del plan; las correcciones no lo cambian sin aviso.
- Responder consultas con foto.
- Ver avance de sus productores asignados (atrasados resaltados).
- Alertas fitosanitarias por zona.

### Productor
- Registro con comunidad y parcelas.
- Elegir cultivo → ver resumen de etapas → "Empezar" (fecha de siembra/trasplante, variedad, superficie, parcela).
- El sistema genera el calendario; el productor confirma cada actividad con su fecha real.
  Si confirma tarde, las actividades siguientes se recalculan desde la fecha real.
  Sin confirmación tras la ventana prevista → aparece como atrasado para el agrónomo.
- Observaciones, fotos y gastos por actividad.
- Consultas al agrónomo.
- Al cosechar: registra rendimiento y publica la oferta desde ese ciclo.

### Comprador
- Registro simple (nombre, teléfono).
- Ver ofertas, filtrar por producto y zona, contactar por WhatsApp.

## Requisitos no funcionales
- Diseño primero para celular, botones grandes, mucha imagen.
- PWA: ver etapas y registrar actividades sin conexión; sincroniza al volver la señal.
- Fotos comprimidas antes de subir.
- Aviso legal: la universidad solo conecta, no responde por ventas.

## Arquitectura propuesta
- Django + PostgreSQL, plantillas Django + HTMX para las pantallas.
- Service worker + IndexedDB (JS mínimo) para modo sin conexión y notificaciones push.
- Apps Django: cuentas, catalogo (cultivos/etapas/actividades), ciclos, consultas, alertas, mercado, reportes.
- Despliegue: VPS con Docker, Nginx, copias de seguridad diarias de la base de datos.

## Modelo de datos
Usuario(rol), Zona, Comunidad, Cultivo, Variedad, Etapa, Actividad,
Parcela, CicloCultivo (con copia del plan), RegistroActividad, Consulta,
Alerta, Notificacion, PrecioReferencia, Oferta.

## Fases
1. Página pública + roles admin/agrónomo/productor + ciclo de cultivo con confirmaciones.
2. Consultas con foto, alertas y notificaciones, reportes, modo sin conexión.
3. Ofertas y comprador con contacto por WhatsApp.

## Pendiente
- Fecha objetivo de la primera versión.
- Docente responsable del sistema.
- Agrónomos disponibles para cargar los 6 cultivos.