from django.contrib.auth.models import AbstractUser
from django.db import models


class Usuario(AbstractUser):
    """Usuario único del sistema con un rol.

    Para productores y compradores el nombre de usuario es su número de celular,
    así inician sesión con algo que recuerdan.
    """

    class Rol(models.TextChoices):
        ADMIN = "admin", "Administrador"
        AGRONOMO = "agronomo", "Agrónomo"
        PRODUCTOR = "productor", "Productor"
        COMPRADOR = "comprador", "Comprador"

    rol = models.CharField(max_length=12, choices=Rol.choices, default=Rol.PRODUCTOR)
    telefono = models.CharField("celular", max_length=20, blank=True)
    comunidad = models.ForeignKey(
        "catalogo.Comunidad", on_delete=models.PROTECT, null=True, blank=True, related_name="usuarios"
    )
    # Solo productores: el admin debe verificarlos antes de que puedan vender.
    verificado = models.BooleanField(default=False)
    verificado_en = models.DateTimeField(null=True, blank=True)
    agronomo = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="productores_asignados",
        limit_choices_to={"rol": "agronomo"},
        verbose_name="agrónomo asignado",
    )
    registrado_por = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    # Foto de perfil: se guarda recortada en cuadrado y reducida (ver PerfilFotoForm).
    foto = models.ImageField("foto de perfil", upload_to="perfiles/", blank=True)

    class Meta:
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"

    def __str__(self):
        return self.get_full_name() or self.username

    @property
    def iniciales(self):
        nombre = self.get_full_name() or self.username
        letras = "".join(p[0] for p in nombre.split()[:2] if p).upper()
        return letras or self.username[:2].upper()

    @property
    def es_admin(self):
        return self.rol == self.Rol.ADMIN or self.is_superuser

    @property
    def es_agronomo(self):
        return self.rol == self.Rol.AGRONOMO

    @property
    def es_productor(self):
        return self.rol == self.Rol.PRODUCTOR

    @property
    def zona(self):
        return self.comunidad.zona if self.comunidad_id else None

    def asignar_agronomo_por_zona(self):
        """Si la zona del productor tiene agrónomo responsable, se lo asigna."""
        if self.es_productor and not self.agronomo_id and self.comunidad_id:
            self.agronomo = self.comunidad.zona.agronomo
