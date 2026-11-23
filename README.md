# AgroValle – Sistema Agropecuario Vallegrande

Sistema web (PWA) de la Carrera de Agropecuaria para acompañar a los productores de Vallegrande:
calendario de cultivo paso a paso, seguimiento de agrónomos y, más adelante, conexión con compradores.
La especificación completa está en [`inicacione.md`](inicacione.md).

## Estado

| Fase | Contenido | Estado |
|---|---|---|
| 1 | Página pública, roles admin/agrónomo/productor, ciclo de cultivo con confirmaciones | **Hecha** |
| 2 | Consultas con foto, alertas y notificaciones push, reportes, registro sin conexión | **Hecha** |
| 3 | Ofertas y comprador con contacto por WhatsApp, precios de referencia | Pendiente (la página pública ya muestra "próximamente") |

### Fase 2 en detalle

- **Consultas con foto** (`apps/consultas`): el productor pregunta desde su ciclo o desde una actividad; le llega al
  agrónomo asignado (si no tiene, a todos los agrónomos y la toma quien responde primero). Conversación con fotos,
  cerrar/reabrir, contador de consultas pendientes en el menú del agrónomo.
- **Alertas** (`apps/alertas`): el agrónomo envía alertas fitosanitarias a zonas concretas (opcionalmente solo a
  quienes tienen un cultivo en curso); el administrador envía avisos masivos (helada, plaga, ferias) a todas o
  algunas zonas. El productor ve las alertas vigentes de su zona en su inicio.
- **Notificaciones**: bandeja interna (campana con contador) + push al teléfono. Se avisa de: consultas nuevas y
  respuestas, alertas, plan nuevo publicado, actividades que tocan hoy, actividades que pasan a atrasadas
  (al productor) y resumen de atrasos (al agrónomo). Los recordatorios se envían una vez al día desde las 06:00.
- **Reportes** (`/panel/reportes/`): productores por zona, superficie en curso por cultivo y zona, cosechas
  estimadas por mes y zona (fecha de cosecha del calendario × rendimiento de referencia del cultivo), cosechas
  registradas, gastos por hectárea, y descarga de todos los ciclos en CSV para Excel.
- **Sin conexión**: el teléfono guarda el calendario completo del productor (cada ciclo y cada actividad) y lo
  muestra sin señal. Confirmar actividades y enviar consultas sin señal las guarda en el teléfono (IndexedDB) y
  se envían solas al volver la señal, con aviso en pantalla. Probado en Edge con el servidor apagado.

## Cómo funciona

- **Contenido versionado.** El agrónomo edita etapas y actividades (borrador) → lo envía a revisión →
  el administrador lo publica. Al publicar se guarda una copia del plan (`Cultivo.plan_publicado`, versión N).
  La página pública y los ciclos nuevos usan siempre esa copia, nunca el borrador.
- **Ciclo de cultivo.** Al pulsar "Empezar", el ciclo copia el plan publicado y genera un registro por actividad
  con su fecha (`fecha de siembra/trasplante + día relativo`).
- **Confirmación tardía.** Si el productor confirma una actividad después de su fecha, las siguientes se corren
  desde la fecha real (conservando los días entre ellas). Confirmar antes no adelanta el calendario.
  Ver `CicloCultivo.recalcular_fechas` en `apps/ciclos/models.py`.
- **Atrasos.** Una actividad sin confirmar pasada su ventana de tolerancia (`ventana_dias`) figura como
  atrasada; el agrónomo ve primero a los productores con atrasos.
- **Correcciones.** Si se publica una versión nueva, los ciclos en curso no cambian: el productor ve un aviso y
  decide si la aplica; solo se reemplazan las actividades que aún no hizo.
- **Asignación por zona.** Cada zona puede tener un agrónomo responsable; los productores que se registran allí
  se le asignan solos. El admin puede cambiar la asignación de uno o de toda la zona.

## Estructura

```
apps/cuentas    Usuario con rol, registro, inicio de sesión con celular, panel del administrador
apps/catalogo   Zonas, comunidades, cultivos, variedades, etapas, actividades, revisión y página pública
apps/ciclos     Parcelas, ciclos de cultivo, calendario, confirmaciones, cosecha, seguimiento del agrónomo
apps/consultas  Consultas productor ↔ agrónomo con fotos
apps/alertas    Alertas por zona, avisos masivos, bandeja de notificaciones, push, recordatorios diarios
apps/reportes   Reportes del administrador y exportación CSV
templates/      Plantillas Django (+ HTMX con hx-boost), manifest y service worker
static/         CSS (diseño primero para celular), JS mínimo, htmx, íconos
deploy/         Nginx y script de copias de seguridad
```

## Desarrollo local (Windows)

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py cargar_datos_iniciales --demo
.\.venv\Scripts\python manage.py runserver
```

Abra http://127.0.0.1:8000.

**Base de datos:** se recomienda desarrollar con PostgreSQL (igual que en producción). Cree un usuario y una base
(en pgAdmin o con `psql`) y agregue al archivo `.env`:

```
DATABASE_URL=postgres://agrovalle:CONTRASEÑA@localhost:5432/agrovalle
```

El usuario necesita permiso `CREATEDB` para que las pruebas creen su base temporal.
Sin `DATABASE_URL` el sistema no arranca y avisa qué falta: solo funciona con PostgreSQL. Usuarios de prueba (contraseña `agrovalle123`):

| Usuario | Rol |
|---|---|
| `admin` | Administrador (también entra a `/admin/` para el catálogo base) |
| `agronomo` | Agrónomo, responsable de la zona Vallegrande |
| `71234567` | Productor con una parcela |

Pruebas: `.\.venv\Scripts\python manage.py test apps`

Notificaciones push en local: `python manage.py generar_vapid` y copiar las dos líneas en `.env`.
Los push se envían con `python manage.py procesar_notificaciones` (una pasada) o `--bucle` (como servicio).
Sin claves VAPID todo funciona igual, solo con la bandeja interna.

## Revisar y probar desde pgAdmin 4

La base aparece en pgAdmin en **Servers → PostgreSQL 18 → Databases → agrovalle**.
Las tablas tienen el prefijo de su app (`ciclos_ciclocultivo`, `catalogo_cultivo`…); para leer los datos
sin unir tablas a mano hay **vistas** en *Schemas → public → Views* (clic derecho → View/Edit Data → All Rows):

| Vista | Muestra |
|---|---|
| `v_productores` | Productor, celular, comunidad, zona, agrónomo, verificado, parcelas y hectáreas |
| `v_ciclos` | Cada ciclo con avance %, atrasadas, gasto, cosecha estimada, versión del plan |
| `v_calendario` | Cada actividad de cada ciclo con su estado (hecha / atrasada / toca / pendiente) |
| `v_atrasadas` | Lo que el agrónomo ve en rojo, con el agrónomo responsable |
| `v_cosechas_estimadas` | Cosecha estimada por mes, zona y cultivo |
| `v_consultas` | Consultas con número de mensajes y fotos |
| `v_notificaciones` | Avisos enviados, si se leyeron y estado del push |

Las vistas se crean con las migraciones (`apps/reportes/migrations/0001_vistas_pgadmin.py`), son de solo
lectura y usan la fecha de Bolivia, igual que la app.

**Guion de pruebas:** abra `deploy/pgadmin/pruebas_pgadmin.sql` en el *Query Tool* (clic derecho en la base
`agrovalle` → Query Tool → ícono de carpeta). Tiene consultas de estructura, pruebas guiadas A–H (qué hacer
en la app y qué debe verse en la base) y un **control de integridad** con 12 verificaciones que deben dar 0.
Seleccione una consulta y pulse F5.

> Las tablas se pueden editar desde pgAdmin, pero es mejor hacer los cambios desde la app: así se
> recalculan las fechas y se envían los avisos. Use pgAdmin para mirar y verificar.

## Contenido inicial

`cargar_datos_iniciales` crea las 5 zonas (municipios de la provincia) con algunas comunidades y los
6 cultivos con las 7 etapas base y actividades de ejemplo. **Es un borrador para que los agrónomos lo revisen:**
los días son aproximados y las dosis dicen "según análisis de suelo e indicación del agrónomo" a propósito.
Las comunidades reales se completan en `/admin/` → Zonas.

## Despliegue en el VPS

Requisitos: un VPS con Docker y Docker Compose (1 GB de RAM alcanza).

```bash
git clone <repositorio> agrovalle && cd agrovalle
cp .env.example .env        # completar clave secreta, dominio y contraseñas
docker compose run --rm web python manage.py generar_vapid   # pegar las claves en .env (una sola vez)
docker compose up -d --build
docker compose exec web python manage.py cargar_datos_iniciales
docker compose exec web python manage.py createsuperuser   # el superusuario actúa como administrador
```

- El servicio `worker` envía los push y los recordatorios diarios; si se detiene, los avisos siguen llegando a la
  bandeja interna y los push pendientes salen cuando vuelve.
- **No cambie las claves VAPID** una vez en uso: los teléfonos tendrían que volver a activar los avisos.
- **HTTPS es obligatorio** para que funcione la PWA (instalar en el celular, modo sin conexión y push).
  Lo más simple: `certbot` en el VPS o Cloudflare delante.
- **Copias de seguridad:** el servicio `backup` guarda un `pg_dump` diario a las 02:30 en `./backups/` y borra
  las de más de 30 días. Conviene copiar esa carpeta fuera del VPS (por ejemplo con `rclone`).
  Restaurar: `docker compose exec -T db pg_restore -U agrovalle -d agrovalle --clean < backups/archivo.dump`
- Las fotos están en el volumen `media`; inclúyalo también en el respaldo.

## Pendiente (de la especificación)

- Fecha objetivo de la primera versión.
- Docente responsable del sistema.
- Agrónomos disponibles para revisar y completar los 6 cultivos.
