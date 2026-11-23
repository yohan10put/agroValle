"""Envía las notificaciones push pendientes y, una vez al día, los recordatorios.

    python manage.py procesar_notificaciones            # una pasada
    python manage.py procesar_notificaciones --bucle    # servicio (worker de Docker)
"""
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.utils import timezone

from apps.alertas.servicios import enviar_push_pendientes, enviar_recordatorios, push_configurado

HORA_RECORDATORIOS = 6  # 06:00, hora de Bolivia


class Command(BaseCommand):
    help = "Envía push pendientes y los recordatorios diarios (desde las 06:00)."

    def add_arguments(self, parser):
        parser.add_argument("--bucle", action="store_true", help="Repetir para siempre.")
        parser.add_argument("--cada", type=int, default=20, help="Segundos entre pasadas (con --bucle).")

    def handle(self, *args, **opts):
        if not push_configurado():
            self.stdout.write(self.style.WARNING("Push sin configurar (VAPID_*): solo bandeja interna."))
        while True:
            close_old_connections()
            try:
                self.pasada()
            except Exception as e:  # el worker no debe morir por un error puntual
                self.stderr.write(f"Error: {e}")
            if not opts["bucle"]:
                break
            time.sleep(opts["cada"])

    def pasada(self):
        if timezone.localtime().hour >= HORA_RECORDATORIOS:
            n = enviar_recordatorios()
            if n is not None:
                self.stdout.write(f"Recordatorios del día: {n}")
        enviadas = enviar_push_pendientes()
        if enviadas:
            self.stdout.write(f"Push enviados: {enviadas}")
