"""Carga el catálogo inicial: zonas, comunidades y los 6 cultivos con sus etapas base.

Uso:
    python manage.py cargar_datos_iniciales           # catálogo
    python manage.py cargar_datos_iniciales --demo    # + usuarios de prueba

IMPORTANTE: las actividades, días y recomendaciones son un BORRADOR DE EJEMPLO para
que los agrónomos de la carrera lo revisen y completen (dosis, insumos, fotos).
No se cargan dosis específicas a propósito.
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.catalogo.models import Actividad, Comunidad, Cultivo, Departamento, Etapa, Provincia, Variedad, Zona
from apps.catalogo.territorio import PROVINCIAS_SANTA_CRUZ
from apps.cuentas.models import Usuario

ZONAS = {
    "Vallegrande": ["Vallegrande (centro)", "Guadalupe"],
    "El Trigal": ["El Trigal"],
    "Moro Moro": ["Moro Moro"],
    "Postrer Valle": ["Postrer Valle"],
    "Pucará": ["Pucará"],
}

ETAPAS_BASE = [
    "Siembra / trasplante",
    "Emergencia y establecimiento",
    "Labores culturales",
    "Riego y fertilización",
    "Control fitosanitario",
    "Cosecha",
    "Poscosecha",
]

DOSIS = "Según análisis de suelo e indicación del agrónomo"

# Rendimiento de referencia aproximado (kg/ha) solo para estimar cosechas en los reportes.
# Deben ajustarlo los agrónomos con datos de la zona.
RENDIMIENTO_REF = {
    "Papa": 8000, "Maíz": 3000, "Pepino": 20000, "Zanahoria": 15000, "Pimentón": 12000, "Tomate": 25000,
}

# (etapa 1-7, día, nombre, ventana, insumos, recomendación)
PLANES = {
    "Papa": {
        "tipo": "directa",
        "detalle": "Tubérculo-semilla",
        "descripcion": "Cultivo principal de los valles. Ciclo de unos 4 a 5 meses según la variedad.",
        "variedades": ["Desirée", "Waych'a", "Alpha"],
        "actividades": [
            (
                1,
                -15,
                "Preparación del suelo (arado y rastra)",
                7,
                "",
                "Incorporar materia orgánica bien descompuesta.",
            ),
            (
                1,
                -2,
                "Selección y desinfección de la semilla",
                3,
                "Tubérculo-semilla brotado",
                "Usar semilla sana, de 40 a 60 g, con brotes cortos y fuertes.",
            ),
            (
                1,
                0,
                "Siembra con fertilización de fondo",
                3,
                "Semilla, abono orgánico, fertilizante de fondo",
                "Colocar el fertilizante al fondo del surco, sin contacto directo con la semilla.",
            ),
            (2, 25, "Revisar emergencia y fallas", 5, "", "Anotar el porcentaje de plantas que nacieron."),
            (3, 35, "Deshierbe", 5, "", ""),
            (3, 45, "Primer aporque", 5, "", "Aporcar con suelo húmedo, cubriendo bien la base de los tallos."),
            (3, 70, "Segundo aporque", 5, "", "Evita que los tubérculos queden expuestos al sol y a la polilla."),
            (4, 10, "Riego de establecimiento (si no llueve)", 4, "", "Riego ligero; evitar encharcamiento."),
            (4, 45, "Fertilización complementaria (con el aporque)", 5, "Fertilizante nitrogenado", ""),
            (4, 65, "Riego en floración y llenado", 5, "", "Es la etapa en que la papa más necesita agua."),
            (
                5,
                40,
                "Monitoreo de plagas (gorgojo de los Andes, polilla)",
                5,
                "",
                "Revisar 10 plantas al azar y anotar lo que ve. Consulte con foto si hay daño.",
            ),
            (
                5,
                60,
                "Monitoreo de tizón tardío",
                5,
                "",
                "Más riesgo con días nublados y lluviosos. Manchas oscuras en hojas: consultar.",
            ),
            (6, 125, "Corte del follaje", 7, "", "Ayuda a que la piel del tubérculo se endurezca."),
            (6, 140, "Cosecha", 10, "", "Cosechar con suelo seco; no dejar los tubérculos al sol."),
            (7, 142, "Selección y clasificación por tamaño", 5, "", "Separar la semilla para el próximo ciclo."),
            (7, 145, "Almacenamiento", 7, "", "Lugar fresco, oscuro y ventilado."),
        ],
    },
    "Maíz": {
        "tipo": "directa",
        "detalle": "Semilla",
        "descripcion": "Para grano o choclo. Ciclo de unos 5 meses para grano seco.",
        "variedades": ["Amarillo duro", "Choclero", "Blanco"],
        "actividades": [
            (1, -15, "Preparación del suelo", 7, "", ""),
            (
                1,
                0,
                "Siembra con fertilización de fondo",
                3,
                "Semilla, fertilizante de fondo",
                "2 a 3 semillas por golpe.",
            ),
            (2, 12, "Revisar emergencia y resembrar fallas", 4, "Semilla", ""),
            (3, 25, "Raleo", 4, "", "Dejar las plantas más vigorosas."),
            (3, 30, "Deshierbe", 5, "", ""),
            (3, 40, "Aporque", 5, "", ""),
            (4, 40, "Fertilización nitrogenada (con el aporque)", 5, "Urea u otro nitrogenado", ""),
            (
                4,
                70,
                "Riego en floración (si no llueve)",
                5,
                "",
                "La falta de agua en floración baja mucho el rendimiento.",
            ),
            (
                5,
                20,
                "Monitoreo de gusano cogollero",
                4,
                "",
                "Revisar el cogollo de 20 plantas; consultar si hay daño.",
            ),
            (5, 60, "Monitoreo de plagas y enfermedades", 5, "", ""),
            (6, 110, "Cosecha de choclo (si es para choclo)", 10, "", ""),
            (6, 150, "Cosecha de grano", 10, "", "Cuando la chala esté seca y el grano duro."),
            (7, 160, "Secado y desgrane", 7, "", ""),
            (7, 170, "Almacenamiento", 7, "Bolsas o silos limpios", "Proteger del gorgojo y la humedad."),
        ],
    },
    "Pepino": {
        "tipo": "directa",
        "detalle": "Semilla",
        "descripcion": "Ciclo corto, de unos 2 a 3 meses. Necesita riego frecuente y tutorado.",
        "variedades": ["Poinsett", "Marketmore"],
        "actividades": [
            (1, -10, "Preparación del suelo y camas", 5, "", ""),
            (1, 0, "Siembra con fertilización de fondo", 3, "Semilla, abono orgánico", ""),
            (2, 7, "Revisar emergencia", 3, "", ""),
            (3, 15, "Raleo", 3, "", ""),
            (3, 20, "Deshierbe", 4, "", ""),
            (
                3,
                25,
                "Tutorado (espalderas)",
                4,
                "Estacas, alambre o pita",
                "Guiar las guías hacia arriba mejora la calidad del fruto.",
            ),
            (4, 5, "Riego frecuente", 2, "", "Riego regular; evitar mojar las hojas."),
            (4, 25, "Fertilización complementaria", 4, "Fertilizante", ""),
            (5, 30, "Monitoreo de oídio y mildiu", 4, "", "Polvo blanco o manchas amarillas en hojas: consultar."),
            (6, 50, "Inicio de cosecha", 5, "", "Cosechar cada 2 a 3 días, frutos de tamaño comercial."),
            (6, 75, "Fin de cosecha", 7, "", ""),
            (7, 76, "Selección y clasificación", 3, "", ""),
        ],
    },
    "Zanahoria": {
        "tipo": "directa",
        "detalle": "Semilla",
        "descripcion": "Necesita suelo suelto y bien mullido. Ciclo de unos 3 a 4 meses.",
        "variedades": ["Chantenay", "Nantes"],
        "actividades": [
            (
                1,
                -10,
                "Preparación del suelo (bien mullido)",
                5,
                "",
                "Sin terrones ni piedras para que la raíz crezca recta.",
            ),
            (
                1,
                0,
                "Siembra con fertilización de fondo",
                3,
                "Semilla, abono orgánico",
                "No usar estiércol fresco: deforma las raíces.",
            ),
            (2, 12, "Revisar emergencia", 5, "", ""),
            (3, 25, "Primer raleo", 4, "", ""),
            (3, 30, "Deshierbe", 5, "", ""),
            (3, 40, "Segundo raleo", 4, "", ""),
            (3, 45, "Aporque ligero", 5, "", "Cubrir los hombros de la raíz para que no se pongan verdes."),
            (4, 5, "Riego de establecimiento", 2, "", "Mantener el suelo húmedo hasta que nazca."),
            (4, 40, "Fertilización complementaria", 5, "Fertilizante", ""),
            (5, 50, "Monitoreo de plagas y enfermedades", 5, "", ""),
            (6, 110, "Cosecha", 10, "", ""),
            (7, 111, "Lavado, selección y clasificación", 3, "", ""),
        ],
    },
    "Pimentón": {
        "tipo": "trasplante",
        "detalle": "Plantín comprado o almácigo propio",
        "descripcion": "Se inicia con plantines. Ciclo de unos 4 a 5 meses desde el trasplante.",
        "variedades": ["California Wonder"],
        "actividades": [
            (1, -10, "Preparación del suelo y surcos", 5, "", ""),
            (
                1,
                -3,
                "Endurecer los plantines",
                3,
                "Plantines",
                "Si hizo almácigo propio, reducir el riego unos días antes.",
            ),
            (
                1,
                0,
                "Trasplante con fertilización de fondo",
                3,
                "Plantines, abono, fertilizante de fondo",
                "Trasplantar en la tarde o en días nublados y regar enseguida.",
            ),
            (2, 7, "Revisar prendimiento y replantar fallas", 3, "Plantines de reserva", ""),
            (3, 20, "Deshierbe", 5, "", ""),
            (3, 30, "Aporque", 5, "", ""),
            (3, 45, "Tutorado", 5, "Estacas y pita", ""),
            (4, 3, "Riego de prendimiento", 2, "", ""),
            (4, 30, "Primera fertilización complementaria", 5, "Fertilizante", ""),
            (4, 60, "Segunda fertilización complementaria", 5, "Fertilizante", ""),
            (5, 25, "Monitoreo de pulgón y mosca blanca", 4, "", ""),
            (5, 60, "Monitoreo de enfermedades", 5, "", ""),
            (6, 100, "Inicio de cosecha", 7, "", ""),
            (6, 140, "Fin de cosecha", 10, "", ""),
            (7, 141, "Selección y clasificación", 3, "", ""),
        ],
    },
    "Tomate": {
        "tipo": "trasplante",
        "detalle": "Plantín comprado o almácigo propio",
        "descripcion": "Se inicia con plantines. Requiere tutorado y podas. Ciclo de unos 4 meses desde el "
        "trasplante.",
        "variedades": ["Río Grande", "Santa Cruz Kada"],
        "actividades": [
            (1, -10, "Preparación del suelo y surcos", 5, "", ""),
            (1, -3, "Endurecer los plantines", 3, "Plantines", ""),
            (
                1,
                0,
                "Trasplante con fertilización de fondo",
                3,
                "Plantines, abono, fertilizante de fondo",
                "Trasplantar en la tarde y regar enseguida.",
            ),
            (2, 7, "Revisar prendimiento y replantar fallas", 3, "Plantines de reserva", ""),
            (3, 20, "Tutorado", 4, "Estacas, alambre y pita", ""),
            (3, 25, "Deshierbe y aporque", 5, "", ""),
            (3, 30, "Poda y desbrote", 4, "Tijera desinfectada", "Quitar los brotes laterales (chupones)."),
            (4, 3, "Riego de prendimiento", 2, "", ""),
            (4, 30, "Primera fertilización complementaria", 5, "Fertilizante", ""),
            (4, 55, "Segunda fertilización complementaria", 5, "Fertilizante", ""),
            (5, 25, "Monitoreo de polilla del tomate (Tuta) y mosca blanca", 4, "", ""),
            (5, 50, "Monitoreo de tizón y otras enfermedades", 5, "", ""),
            (6, 80, "Inicio de cosecha", 7, "", "Cosechar en estado pintón si el mercado está lejos."),
            (6, 120, "Fin de cosecha", 10, "", ""),
            (7, 121, "Selección y clasificación", 3, "Cajas limpias", ""),
        ],
    },
}


class Command(BaseCommand):
    help = "Carga zonas, comunidades y los 6 cultivos con etapas base (borrador de ejemplo)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--demo", action="store_true", help="Crea usuarios de prueba (admin, agrónomo, productor)."
        )
        parser.add_argument("--sin-publicar", action="store_true", help="Deja los cultivos en borrador.")

    @transaction.atomic
    def handle(self, *args, **opts):
        dep, _ = Departamento.objects.get_or_create(nombre="Santa Cruz")
        for nombre_prov in PROVINCIAS_SANTA_CRUZ:
            Provincia.objects.get_or_create(departamento=dep, nombre=nombre_prov)
        prov = Provincia.objects.get(departamento=dep, nombre="Vallegrande")
        for nombre_zona, comunidades in ZONAS.items():
            zona, _ = Zona.objects.get_or_create(nombre=nombre_zona, defaults={"provincia": prov})
            if zona.provincia_id is None:
                zona.provincia = prov
                zona.save(update_fields=["provincia"])
            for c in comunidades:
                Comunidad.objects.get_or_create(zona=zona, nombre=c)
        self.stdout.write(f"Zonas: {Zona.objects.count()}, comunidades: {Comunidad.objects.count()}")

        for nombre, datos in PLANES.items():
            cultivo, creado = Cultivo.objects.get_or_create(
                nombre=nombre,
                defaults={
                    "tipo_inicio": datos["tipo"],
                    "detalle_inicio": datos["detalle"],
                    "descripcion": datos["descripcion"],
                },
            )
            if cultivo.rendimiento_ref_kg_ha is None:
                cultivo.rendimiento_ref_kg_ha = RENDIMIENTO_REF.get(nombre)
                cultivo.save(update_fields=["rendimiento_ref_kg_ha"])
            if not creado:
                self.stdout.write(f"  {nombre}: ya existe, no se modifica su plan.")
                continue
            etapas = {
                i: Etapa.objects.create(cultivo=cultivo, orden=i, nombre=n) for i, n in enumerate(ETAPAS_BASE, 1)
            }
            for orden, (et, dia, act, ventana, insumos, reco) in enumerate(datos["actividades"], 1):
                Actividad.objects.create(
                    etapa=etapas[et],
                    orden=orden,
                    nombre=act,
                    dia_relativo=dia,
                    ventana_dias=ventana,
                    insumos=insumos,
                    dosis=DOSIS if insumos and et in (1, 4) else "",
                    recomendaciones=reco,
                )
            for v in datos["variedades"]:
                Variedad.objects.get_or_create(cultivo=cultivo, nombre=v)
            if not opts["sin_publicar"]:
                cultivo.publicar()
            self.stdout.write(self.style.SUCCESS(f"  {nombre}: {len(datos['actividades'])} actividades"))

        if opts["demo"]:
            self._demo()

    def _demo(self):
        def crear(username, rol, nombre, apellido, **extra):
            u, creado = Usuario.objects.get_or_create(
                username=username,
                defaults={"rol": rol, "first_name": nombre, "last_name": apellido, **extra},
            )
            if creado:
                u.set_password("agrovalle123")
                u.save()
            return u

        crear("admin", "admin", "Admin", "Sistema", is_staff=True, is_superuser=True)
        agro = crear("agronomo", "agronomo", "Ana", "Rojas", telefono="70000001")
        zona = Zona.objects.get(nombre="Vallegrande")
        zona.agronomo = agro
        zona.save()
        com = Comunidad.objects.filter(zona=zona).first()
        prod = crear("71234567", "productor", "Juan", "Pérez", telefono="71234567", comunidad=com, agronomo=agro)
        if not prod.parcelas.exists():
            prod.parcelas.create(nombre="La de abajo", comunidad=com, superficie_ha=1.5)
        self.stdout.write(
            self.style.WARNING(
                "Usuarios de prueba (contraseña: agrovalle123): admin, agronomo, 71234567 (productor). "
                "¡No usar en producción!"
            )
        )
