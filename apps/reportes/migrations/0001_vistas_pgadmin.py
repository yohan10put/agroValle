"""Vistas SQL para consultar el sistema desde pgAdmin.

Aparecen en pgAdmin en: agrovalle → Schemas → public → Views.
Son de solo lectura y se calculan en el momento: siempre muestran datos actuales.
La lógica de "atrasada" y "toca" es la misma que usa la aplicación
(RegistroActividad.estado en apps/ciclos/models.py).
"""
from django.db import migrations

VISTAS = {
    "v_productores": """
        SELECT u.id,
               trim(u.first_name || ' ' || u.last_name) AS productor,
               u.username AS celular,
               com.nombre AS comunidad,
               z.nombre AS zona,
               trim(a.first_name || ' ' || a.last_name) AS agronomo,
               u.verificado,
               u.is_active AS activo,
               u.date_joined::date AS registrado,
               CASE WHEN u.registrado_por_id IS NULL THEN 'autoregistro' ELSE 'en campo' END AS forma_registro,
               (SELECT count(*) FROM ciclos_parcela p WHERE p.productor_id = u.id AND p.activa) AS parcelas,
               (SELECT coalesce(sum(p.superficie_ha), 0) FROM ciclos_parcela p WHERE p.productor_id = u.id AND p.activa) AS ha_parcelas,
               (SELECT count(*) FROM ciclos_ciclocultivo c WHERE c.productor_id = u.id AND c.estado = 'activo') AS ciclos_en_curso
          FROM cuentas_usuario u
          LEFT JOIN catalogo_comunidad com ON com.id = u.comunidad_id
          LEFT JOIN catalogo_zona z ON z.id = com.zona_id
          LEFT JOIN cuentas_usuario a ON a.id = u.agronomo_id
         WHERE u.rol = 'productor'
    """,
    "v_calendario": """
        SELECT r.id AS registro_id,
               r.ciclo_id,
               trim(u.first_name || ' ' || u.last_name) AS productor,
               cu.nombre AS cultivo,
               r.etapa_orden,
               r.etapa_nombre AS etapa,
               r.nombre AS actividad,
               r.dia_relativo AS dia,
               r.fecha_programada,
               r.fecha_programada + r.ventana_dias AS fecha_limite,
               r.fecha_real,
               CASE
                 WHEN r.fecha_real IS NOT NULL THEN 'hecha'
                 WHEN CURRENT_DATE > r.fecha_programada + r.ventana_dias THEN 'atrasada'
                 WHEN r.fecha_programada <= CURRENT_DATE THEN 'toca'
                 ELSE 'pendiente'
               END AS estado,
               CASE WHEN r.fecha_real IS NULL AND CURRENT_DATE > r.fecha_programada
                    THEN CURRENT_DATE - r.fecha_programada ELSE 0 END AS dias_atraso,
               r.observacion,
               r.gasto_bs,
               (r.foto <> '') AS tiene_foto,
               c.estado AS estado_ciclo
          FROM ciclos_registroactividad r
          JOIN ciclos_ciclocultivo c ON c.id = r.ciclo_id
          JOIN catalogo_cultivo cu ON cu.id = c.cultivo_id
          JOIN cuentas_usuario u ON u.id = c.productor_id
    """,
    "v_ciclos": """
        SELECT c.id,
               trim(u.first_name || ' ' || u.last_name) AS productor,
               u.username AS celular,
               z.nombre AS zona,
               com.nombre AS comunidad,
               cu.nombre AS cultivo,
               v.nombre AS variedad,
               p.nombre AS parcela,
               c.superficie_ha,
               c.fecha_inicio,
               c.estado,
               c.version_plan,
               cu.version AS version_publicada,
               (cu.version > c.version_plan AND c.estado = 'activo') AS hay_plan_nuevo,
               count(r.id) AS actividades,
               count(r.fecha_real) AS hechas,
               CASE WHEN count(r.id) = 0 THEN 0 ELSE round(100.0 * count(r.fecha_real) / count(r.id)) END AS avance_pct,
               count(*) FILTER (WHERE c.estado = 'activo' AND r.fecha_real IS NULL
                                AND CURRENT_DATE > r.fecha_programada + r.ventana_dias) AS atrasadas,
               coalesce(sum(r.gasto_bs), 0) AS gasto_bs,
               coalesce(
                 min(coalesce(r.fecha_real, r.fecha_programada)) FILTER (
                   WHERE r.etapa_nombre ILIKE '%cosecha%' AND r.etapa_nombre NOT ILIKE 'pos%' AND r.nombre ILIKE '%cosecha%'),
                 min(coalesce(r.fecha_real, r.fecha_programada)) FILTER (
                   WHERE r.etapa_nombre ILIKE '%cosecha%' AND r.etapa_nombre NOT ILIKE 'pos%'),
                 max(coalesce(r.fecha_real, r.fecha_programada))
               ) AS cosecha_estimada,
               round(c.superficie_ha * cu.rendimiento_ref_kg_ha) AS kg_estimados,
               c.fecha_cosecha,
               c.rendimiento_kg
          FROM ciclos_ciclocultivo c
          JOIN cuentas_usuario u ON u.id = c.productor_id
          JOIN catalogo_cultivo cu ON cu.id = c.cultivo_id
          JOIN ciclos_parcela p ON p.id = c.parcela_id
          JOIN catalogo_comunidad com ON com.id = p.comunidad_id
          JOIN catalogo_zona z ON z.id = com.zona_id
          LEFT JOIN catalogo_variedad v ON v.id = c.variedad_id
          LEFT JOIN ciclos_registroactividad r ON r.ciclo_id = c.id
         GROUP BY c.id, u.id, z.nombre, com.nombre, cu.nombre, cu.version, cu.rendimiento_ref_kg_ha, v.nombre, p.nombre
    """,
    "v_atrasadas": """
        SELECT k.registro_id, k.ciclo_id, k.productor, pr.celular, pr.zona, pr.agronomo,
               k.cultivo, k.etapa, k.actividad, k.fecha_programada, k.fecha_limite, k.dias_atraso
          FROM v_calendario k
          JOIN ciclos_ciclocultivo c ON c.id = k.ciclo_id
          JOIN v_productores pr ON pr.id = c.productor_id
         WHERE k.estado = 'atrasada' AND k.estado_ciclo = 'activo'
    """,
    "v_cosechas_estimadas": """
        SELECT date_trunc('month', cosecha_estimada)::date AS mes,
               zona, cultivo,
               count(*) AS ciclos,
               sum(superficie_ha) AS ha,
               sum(kg_estimados) AS kg_estimados
          FROM v_ciclos
         WHERE estado = 'activo'
         GROUP BY 1, 2, 3
    """,
    "v_consultas": """
        SELECT q.id,
               q.asunto,
               trim(u.first_name || ' ' || u.last_name) AS productor,
               coalesce(trim(a.first_name || ' ' || a.last_name), '(sin asignar)') AS agronomo,
               cu.nombre AS cultivo,
               q.estado,
               (SELECT count(*) FROM consultas_mensaje m WHERE m.consulta_id = q.id) AS mensajes,
               (SELECT count(*) FROM consultas_mensaje m WHERE m.consulta_id = q.id AND m.foto <> '') AS fotos,
               q.creada,
               q.actualizada
          FROM consultas_consulta q
          JOIN cuentas_usuario u ON u.id = q.productor_id
          LEFT JOIN cuentas_usuario a ON a.id = q.agronomo_id
          LEFT JOIN ciclos_ciclocultivo c ON c.id = q.ciclo_id
          LEFT JOIN catalogo_cultivo cu ON cu.id = c.cultivo_id
    """,
    "v_notificaciones": """
        SELECT n.id,
               u.username AS usuario,
               u.rol,
               n.titulo,
               n.texto,
               n.leida,
               n.push AS estado_push,
               n.creada
          FROM alertas_notificacion n
          JOIN cuentas_usuario u ON u.id = n.usuario_id
    """,
}

ORDEN_BORRADO = ["v_cosechas_estimadas", "v_atrasadas", "v_ciclos", "v_calendario", "v_consultas",
                 "v_notificaciones", "v_productores"]


# "Hoy" en hora de Bolivia, sin depender de la zona horaria de la sesión
# (Django usa UTC; pgAdmin, la del servidor).
HOY = "(now() AT TIME ZONE 'America/La_Paz')::date"


def crear(apps, schema_editor):
    for nombre in ORDEN_BORRADO:
        schema_editor.execute(f"DROP VIEW IF EXISTS {nombre}")
    for nombre, sql in VISTAS.items():
        sql = sql.replace("CURRENT_DATE", HOY)
        # params=None: el SQL contiene '%' (ILIKE) y no debe tratarse como marcador.
        schema_editor.execute(f"CREATE VIEW {nombre} AS {sql}", params=None)
        schema_editor.execute(f"COMMENT ON VIEW {nombre} IS 'AgroValle: vista de solo lectura para pgAdmin'", params=None)


def borrar(apps, schema_editor):
    for nombre in ORDEN_BORRADO:
        schema_editor.execute(f"DROP VIEW IF EXISTS {nombre}")


class Migration(migrations.Migration):
    dependencies = [
        ("cuentas", "0001_initial"),
        ("catalogo", "0003_cultivo_rendimiento_ref_kg_ha"),
        ("ciclos", "0002_initial"),
        ("consultas", "0001_initial"),
        ("alertas", "0001_initial"),
    ]

    operations = [migrations.RunPython(crear, borrar)]
