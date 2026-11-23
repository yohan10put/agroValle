-- =====================================================================
--  AgroValle · Pruebas desde pgAdmin 4
-- =====================================================================
--  Cómo usarlo:
--   1. En pgAdmin: Servers → PostgreSQL 18 → Databases → agrovalle
--      (clic derecho) → Query Tool.  Abra este archivo (ícono de carpeta).
--   2. Seleccione UNA consulta con el mouse y pulse F5 (o el botón ▶).
--      Si ejecuta todo el archivo, pgAdmin solo muestra el último resultado.
--   3. Las "PRUEBAS GUIADAS" le dicen qué hacer en la app
--      (http://127.0.0.1:8000) y qué debe ver aquí después.
--
--  Las vistas v_* son de solo lectura y muestran siempre datos actuales.
--  Están en: agrovalle → Schemas → public → Views.
--  (clic derecho en una vista → View/Edit Data → All Rows)
--
--  Usuarios de prueba (contraseña agrovalle123):
--    admin · agronomo · 71234567 (productor Juan Pérez)
-- =====================================================================


-- ---------------------------------------------------------------------
-- 0. CONEXIÓN Y ESTRUCTURA
-- ---------------------------------------------------------------------

-- 0.1 ¿Estoy en la base correcta?
SELECT current_database() AS base, current_user AS usuario,
       (now() AT TIME ZONE 'America/La_Paz')::date AS hoy_en_bolivia,
       version();

-- 0.2 Tablas del sistema con su cantidad de filas
SELECT relname AS tabla, n_live_tup AS filas_aprox
  FROM pg_stat_user_tables
 WHERE relname NOT LIKE 'auth_%' AND relname NOT LIKE 'django_%'
 ORDER BY relname;

-- 0.3 Migraciones aplicadas (deben estar todas las apps)
SELECT app, count(*) AS migraciones, max(applied)::date AS ultima
  FROM django_migrations GROUP BY app ORDER BY app;


-- ---------------------------------------------------------------------
-- 1. CATÁLOGO
-- ---------------------------------------------------------------------

-- 1.1 Cultivos: estado de revisión, versión publicada y contenido
SELECT c.nombre, c.tipo_inicio, c.estado, c.version, c.rendimiento_ref_kg_ha,
       count(DISTINCT e.id) AS etapas, count(a.id) AS actividades,
       jsonb_array_length(c.plan_publicado::jsonb -> 'etapas') AS etapas_publicadas
  FROM catalogo_cultivo c
  LEFT JOIN catalogo_etapa e ON e.cultivo_id = c.id
  LEFT JOIN catalogo_actividad a ON a.etapa_id = e.id
 GROUP BY c.id ORDER BY c.nombre;

-- 1.2 Plan de un cultivo: etapas y actividades con su día
SELECT e.orden, e.nombre AS etapa, a.dia_relativo AS dia, a.nombre AS actividad,
       a.ventana_dias AS tolerancia, a.insumos, a.dosis
  FROM catalogo_actividad a
  JOIN catalogo_etapa e ON e.id = a.etapa_id
  JOIN catalogo_cultivo c ON c.id = e.cultivo_id
 WHERE c.nombre = 'Papa'               -- cambie el cultivo aquí
 ORDER BY a.dia_relativo, e.orden;

-- 1.3 Zonas, comunidades y agrónomo responsable
SELECT z.nombre AS zona, com.nombre AS comunidad,
       coalesce(a.first_name || ' ' || a.last_name, '(sin agrónomo)') AS agronomo
  FROM catalogo_zona z
  JOIN catalogo_comunidad com ON com.zona_id = z.id
  LEFT JOIN cuentas_usuario a ON a.id = z.agronomo_id
 ORDER BY z.nombre, com.nombre;

-- 1.4 Usuarios por rol
SELECT rol, count(*) AS usuarios, count(*) FILTER (WHERE is_active) AS activos
  FROM cuentas_usuario GROUP BY rol ORDER BY rol;


-- ---------------------------------------------------------------------
-- PRUEBA GUIADA A · Registro de productor
--   En la app: "Soy productor: registrarme" con un celular nuevo
--   (ej. 76543210), comunidad de la zona Vallegrande y una parcela.
--   Esperado: aparece arriba, sin verificar, con agrónomo "Ana Rojas"
--   (asignado por zona) y forma_registro = autoregistro.
-- ---------------------------------------------------------------------
SELECT * FROM v_productores ORDER BY registrado DESC, id DESC;

--   Luego, como admin: Panel → Productores → (el nuevo) → "Verificar".
--   Esperado: verificado = true y fecha de verificación.
SELECT username, verificado, verificado_en FROM cuentas_usuario
 WHERE rol = 'productor' ORDER BY id DESC LIMIT 5;


-- ---------------------------------------------------------------------
-- PRUEBA GUIADA B · Empezar un cultivo
--   En la app (como productor): Sembrar → Tomate → Empezar
--   (fecha de trasplante de hoy, plantín comprado).
--   Esperado: un ciclo nuevo con avance 0 % y sus 15 actividades.
-- ---------------------------------------------------------------------
SELECT * FROM v_ciclos ORDER BY id DESC;

-- Calendario del último ciclo creado
SELECT etapa_orden AS n, etapa, actividad, dia, fecha_programada, fecha_limite, fecha_real, estado
  FROM v_calendario
 WHERE ciclo_id = (SELECT max(id) FROM ciclos_ciclocultivo)
 ORDER BY dia, etapa_orden;


-- ---------------------------------------------------------------------
-- PRUEBA GUIADA C · Confirmar TARDE y recálculo de fechas
--   En la app: abra una actividad pendiente y confirme con una fecha
--   real POSTERIOR a la programada (ej. 5 días después, si ya pasó).
--   Esperado: las actividades siguientes se corren esos mismos días.
--   La columna "corrida_dias" muestra cuánto se movió cada una
--   respecto al plan original (fecha de inicio + día).
-- ---------------------------------------------------------------------
SELECT r.dia_relativo AS dia, r.nombre AS actividad,
       c.fecha_inicio + r.dia_relativo AS fecha_segun_plan,
       r.fecha_programada,
       r.fecha_programada - (c.fecha_inicio + r.dia_relativo) AS corrida_dias,
       r.fecha_real, r.observacion, r.gasto_bs
  FROM ciclos_registroactividad r
  JOIN ciclos_ciclocultivo c ON c.id = r.ciclo_id
 WHERE c.id = (SELECT max(id) FROM ciclos_ciclocultivo)   -- o ponga el id del ciclo
 ORDER BY r.dia_relativo, r.etapa_orden, r.orden;


-- ---------------------------------------------------------------------
-- PRUEBA GUIADA D · Actividades atrasadas (lo que ve el agrónomo)
--   Esperado: actividades sin confirmar cuya fecha límite
--   (programada + tolerancia) ya pasó. Deben coincidir con las
--   marcadas en rojo en la pantalla "Mis productores" del agrónomo.
-- ---------------------------------------------------------------------
SELECT * FROM v_atrasadas ORDER BY dias_atraso DESC;

-- Para generar un atraso de prueba: empiece un cultivo con fecha de
-- siembra de hace 40 días y vuelva a ejecutar la consulta anterior.


-- ---------------------------------------------------------------------
-- PRUEBA GUIADA E · Consulta con foto
--   En la app (productor): Consultas → Nueva → asunto, texto y foto.
--   Como agrónomo: responder.  Esperado: estado "respondida",
--   2 mensajes, 1 foto, y notificaciones para ambos.
-- ---------------------------------------------------------------------
SELECT * FROM v_consultas ORDER BY actualizada DESC;

SELECT m.consulta_id, u.username AS autor, m.texto, m.foto, m.creado
  FROM consultas_mensaje m LEFT JOIN cuentas_usuario u ON u.id = m.autor_id
 ORDER BY m.consulta_id DESC, m.creado;


-- ---------------------------------------------------------------------
-- PRUEBA GUIADA F · Alerta por zona y notificaciones
--   En la app (agrónomo): Alertas → Nueva alerta → tipo Plaga,
--   zona Vallegrande.  Esperado: n_destinatarios = productores de esa
--   zona, y una notificación por cada uno (leida = false).
-- ---------------------------------------------------------------------
SELECT a.id, a.tipo, a.titulo, a.vigente_hasta, a.n_destinatarios,
       string_agg(z.nombre, ', ') AS zonas, au.username AS autor
  FROM alertas_alerta a
  LEFT JOIN alertas_alerta_zonas az ON az.alerta_id = a.id
  LEFT JOIN catalogo_zona z ON z.id = az.zona_id
  LEFT JOIN cuentas_usuario au ON au.id = a.autor_id
 GROUP BY a.id, au.username ORDER BY a.id DESC;

SELECT * FROM v_notificaciones ORDER BY creada DESC LIMIT 50;

-- Resumen de envío push (sin = el usuario no activó avisos en su teléfono)
SELECT estado_push, count(*) FROM v_notificaciones GROUP BY 1;


-- ---------------------------------------------------------------------
-- PRUEBA GUIADA G · Nueva versión del plan
--   En la app (agrónomo): Cultivos → Papa → editar una actividad →
--   Enviar a revisión.  Como admin: Revisión → Publicar.
--   Esperado: version_publicada sube y los ciclos de papa en curso
--   quedan con hay_plan_nuevo = true hasta que el productor lo aplique.
-- ---------------------------------------------------------------------
SELECT id, productor, cultivo, version_plan, version_publicada, hay_plan_nuevo
  FROM v_ciclos WHERE estado = 'activo' ORDER BY cultivo;


-- ---------------------------------------------------------------------
-- PRUEBA GUIADA H · Cosecha
--   En la app (productor): ciclo → Registrar cosecha (kg).
--   Esperado: estado = cosechado, con fecha y rendimiento.
-- ---------------------------------------------------------------------
SELECT id, productor, cultivo, superficie_ha, estado, fecha_cosecha, rendimiento_kg,
       round(rendimiento_kg / nullif(superficie_ha, 0)) AS kg_por_ha
  FROM v_ciclos WHERE estado = 'cosechado' ORDER BY fecha_cosecha DESC;


-- ---------------------------------------------------------------------
-- 2. REPORTES (deben coincidir con Panel → Reportes en la app)
-- ---------------------------------------------------------------------

-- 2.1 Superficie en curso por cultivo y zona
SELECT cultivo, zona, count(*) AS ciclos, sum(superficie_ha) AS ha
  FROM v_ciclos WHERE estado = 'activo'
 GROUP BY ROLLUP (cultivo, zona) ORDER BY cultivo NULLS LAST, zona NULLS LAST;

-- 2.2 Cosechas estimadas por mes y zona
SELECT to_char(mes, 'TMMon YYYY') AS mes, zona, cultivo, ciclos, ha, kg_estimados
  FROM v_cosechas_estimadas ORDER BY v_cosechas_estimadas.mes, zona, cultivo;

-- 2.3 Gasto registrado por hectárea
SELECT cultivo, count(*) AS ciclos, sum(gasto_bs) AS total_bs,
       round(sum(gasto_bs) / nullif(sum(superficie_ha), 0)) AS bs_por_ha
  FROM v_ciclos WHERE estado <> 'cancelado' AND gasto_bs > 0
 GROUP BY cultivo ORDER BY cultivo;


-- ---------------------------------------------------------------------
-- 3. CONTROL DE INTEGRIDAD
--    Todas las filas deben tener problemas = 0.
-- ---------------------------------------------------------------------
SELECT control, problemas FROM (
  SELECT 1 AS n, 'Ciclos en curso sin actividades' AS control,
         (SELECT count(*) FROM ciclos_ciclocultivo c WHERE c.estado = 'activo'
           AND NOT EXISTS (SELECT 1 FROM ciclos_registroactividad r WHERE r.ciclo_id = c.id)) AS problemas
  UNION ALL
  SELECT 2, 'Actividades confirmadas con fecha futura',
         (SELECT count(*) FROM ciclos_registroactividad
           WHERE fecha_real > (now() AT TIME ZONE 'America/La_Paz')::date)
  UNION ALL
  SELECT 3, 'Ciclos con más superficie que su parcela',
         (SELECT count(*) FROM ciclos_ciclocultivo c JOIN ciclos_parcela p ON p.id = c.parcela_id
           WHERE c.superficie_ha > p.superficie_ha)
  UNION ALL
  SELECT 4, 'Ciclos en parcela de otro productor',
         (SELECT count(*) FROM ciclos_ciclocultivo c JOIN ciclos_parcela p ON p.id = c.parcela_id
           WHERE p.productor_id <> c.productor_id)
  UNION ALL
  SELECT 5, 'Productores con "agrónomo" que no es agrónomo',
         (SELECT count(*) FROM cuentas_usuario u JOIN cuentas_usuario a ON a.id = u.agronomo_id
           WHERE a.rol <> 'agronomo')
  UNION ALL
  SELECT 6, 'Ciclos cosechados sin rendimiento o sin fecha',
         (SELECT count(*) FROM ciclos_ciclocultivo
           WHERE estado = 'cosechado' AND (rendimiento_kg IS NULL OR fecha_cosecha IS NULL))
  UNION ALL
  SELECT 7, 'Consultas sin mensajes',
         (SELECT count(*) FROM consultas_consulta q
           WHERE NOT EXISTS (SELECT 1 FROM consultas_mensaje m WHERE m.consulta_id = q.id))
  UNION ALL
  SELECT 8, 'Cultivos publicados sin plan guardado',
         (SELECT count(*) FROM catalogo_cultivo
           WHERE version > 0 AND (plan_publicado::jsonb -> 'etapas') IS NULL)
  UNION ALL
  SELECT 9, 'Ciclos con versión de plan mayor a la publicada',
         (SELECT count(*) FROM ciclos_ciclocultivo c JOIN catalogo_cultivo cu ON cu.id = c.cultivo_id
           WHERE c.version_plan > cu.version)
  UNION ALL
  SELECT 10, 'Actividades duplicadas en un mismo ciclo',
         (SELECT count(*) FROM (SELECT ciclo_id, actividad_id FROM ciclos_registroactividad
                                 GROUP BY 1, 2 HAVING count(*) > 1) d)
  UNION ALL
  SELECT 11, 'Push trabados en "enviando" (más de 10 min)',
         (SELECT count(*) FROM alertas_notificacion
           WHERE push = 'enviando' AND creada < now() - interval '10 minutes')
  UNION ALL
  SELECT 12, 'Productores sin comunidad',
         (SELECT count(*) FROM cuentas_usuario WHERE rol = 'productor' AND comunidad_id IS NULL)
) t ORDER BY n;
