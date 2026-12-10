"""Deja solo los 6 cultivos principales y completa su información técnica.

    python manage.py actualizar_cultivos            # aplica y publica
    python manage.py actualizar_cultivos --simular  # muestra qué haría, sin guardar

- Borra los cultivos que no son Papa, Maíz, Pepino, Zanahoria, Pimentón o Tomate, siempre que
  no tengan ciclos, ofertas ni pedidos (esos se avisan y se dejan).
- Reemplaza la ficha mezclada "Pudrición blanda y nematodos del nudo" de la zanahoria por dos fichas.
- Completa nombre científico, descripción, etapas y, en cada actividad, los pasos, la recomendación
  y los datos clave (ver ``apps/catalogo/contenido_cultivos.py``).
- Publica una versión nueva de cada cultivo cuyo plan cambió.

Se puede correr varias veces: lo que ya está al día no se vuelve a publicar.
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.catalogo.contenido_cultivos import CONTENIDO, FICHA_MEZCLADA, FICHAS_ZANAHORIA
from apps.catalogo.models import Actividad, Cultivo
from apps.enfermedades.models import Enfermedad


class _Simulacion(Exception):
    pass


class Command(BaseCommand):
    help = "Deja solo los 6 cultivos principales y completa su información técnica."

    def add_arguments(self, parser):
        parser.add_argument("--simular", action="store_true", help="Muestra los cambios sin guardarlos.")
        parser.add_argument("--sin-publicar", action="store_true", help="Actualiza sin publicar versión nueva.")

    def handle(self, *args, **opts):
        try:
            with transaction.atomic():
                self._borrar_cultivos_sobrantes()
                self._corregir_fichas()
                for nombre, datos in CONTENIDO.items():
                    self._completar(nombre, datos, publicar=not opts["sin_publicar"])
                if opts["simular"]:
                    raise _Simulacion
        except _Simulacion:
            self.stdout.write(self.style.WARNING("Simulación: no se guardó nada."))

    # ---------------------------------------------------------------- borrar
    def _borrar_cultivos_sobrantes(self):
        for cultivo in Cultivo.objects.exclude(nombre__in=CONTENIDO.keys()):
            en_uso = cultivo.ciclos.exists() or cultivo.ofertas.exists() or cultivo.pedidos.exists()
            if en_uso:
                self.stdout.write(self.style.WARNING(f"  {cultivo.nombre}: tiene ciclos o ventas, no se borra."))
                continue
            n_fichas = cultivo.enfermedades.count()
            cultivo.enfermedades.all().delete()
            cultivo.delete()
            self.stdout.write(f"  Borrado el cultivo «{cultivo.nombre}» ({n_fichas} fichas de plagas).")

    def _corregir_fichas(self):
        nombre_cultivo, nombre_ficha = FICHA_MEZCLADA
        cultivo = Cultivo.objects.filter(nombre=nombre_cultivo).first()
        if cultivo is None:
            return
        borradas, _ = Enfermedad.objects.filter(cultivo=cultivo, nombre=nombre_ficha).delete()
        if borradas:
            self.stdout.write(f"  Borrada la ficha «{nombre_ficha}» (mezclaba bacteria y nematodo).")
        for ficha in FICHAS_ZANAHORIA:
            datos = dict(ficha)
            nombre = datos.pop("nombre")
            _, creada = Enfermedad.objects.get_or_create(cultivo=cultivo, nombre=nombre, defaults=datos)
            if creada:
                self.stdout.write(f"  Nueva ficha «{nombre}» en {nombre_cultivo}.")
        # El TSWV casi no afecta al pepino: se deja como riesgo general de virus.
        for e in Enfermedad.objects.filter(cultivo__nombre="Pepino", como_afecta__contains="como el TSWV"):
            e.como_afecta = e.como_afecta.replace("transmite virus como el TSWV", "puede transmitir virus")
            e.save(update_fields=["como_afecta"])

    # ------------------------------------------------------------- completar
    def _completar(self, nombre, datos, publicar):
        cultivo = Cultivo.objects.filter(nombre=nombre).first()
        if cultivo is None:
            self.stdout.write(self.style.WARNING(f"  {nombre}: no existe, se omite."))
            return
        cultivo.nombre_cientifico = datos["nombre_cientifico"]
        cultivo.descripcion = datos["descripcion"]
        cultivo.save(update_fields=["nombre_cientifico", "descripcion"])

        # Solo la descripción: la duración de las etapas no se toca, porque estas etapas se
        # superponen y la ficha del agrónomo suma las duraciones para dar el total del cultivo.
        for etapa in cultivo.etapas.all():
            texto = datos["etapas"].get(etapa.orden)
            if texto:
                etapa.descripcion = texto
                etapa.save(update_fields=["descripcion"])

        actividades = {a.nombre: a for a in Actividad.objects.filter(etapa__cultivo=cultivo)}
        faltan = []
        for nombre_act, contenido in datos["actividades"].items():
            act = actividades.get(nombre_act)
            if act is None:
                faltan.append(nombre_act)
                continue
            pasos, reco, clave = contenido[:3]
            extra = contenido[3] if len(contenido) > 3 else {}
            act.descripcion = pasos
            act.recomendaciones = reco
            act.datos_clave = clave
            for campo, valor in extra.items():
                setattr(act, campo, valor)
            act.save()
        if faltan:
            self.stdout.write(self.style.WARNING(f"  {nombre}: no se encontraron {', '.join(faltan)}."))

        if publicar and self._plan_cambio(cultivo):
            cultivo.publicar()
            self.stdout.write(self.style.SUCCESS(f"  {nombre}: completado y publicado (versión {cultivo.version})."))
        else:
            self.stdout.write(f"  {nombre}: completado.")

    @staticmethod
    def _plan_cambio(cultivo):
        if cultivo.estado != Cultivo.Estado.PUBLICADO:
            return True
        anterior = {k: v for k, v in (cultivo.plan_publicado or {}).items() if k != "version"}
        return anterior != cultivo.generar_plan()
