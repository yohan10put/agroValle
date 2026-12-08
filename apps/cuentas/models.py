from django.contrib.auth.models import AbstractUser
from django.db import models

# Permisos del panel de administración: (código, nombre, qué permite).
# Cada pantalla del panel pide uno de estos (ver permisos.py).
PERMISOS = (
    ("productores", "Productores", "Ver productores, verificarlos y asignarles agrónomo"),
    ("roles", "Roles y cuentas", "Crear roles, dar permisos, crear agrónomos y ver compradores"),
    ("revision", "Revisión", "Revisar y publicar los cultivos que envían los agrónomos"),
    ("cultivos", "Cultivos", "Editar cultivos, etapas y actividades"),
    ("consultas", "Consultas", "Ver y responder las consultas de los productores"),
    ("enfermedades", "Enfermedades e IA", "Editar fichas de enfermedades y la configuración de la IA"),
    ("alertas", "Avisos masivos", "Enviar avisos de helada, plaga o feria"),
    ("zonas", "Zonas y comunidades", "Crear y editar zonas, comunidades y su agrónomo"),
    ("mercado", "Mercado", "Ver y moderar ofertas y pedidos"),
    ("reportes", "Reportes", "Ver reportes y descargar Excel"),
    ("portada", "Portada", "Editar los textos de la página pública"),
)
CODIGOS_PERMISOS = frozenset(c for c, _, _ in PERMISOS)


class RolUsuario(models.Model):
    """Rol con nombre propio y permisos.

    El tipo decide qué aplicación usa la persona (panel, agrónomo, productor o
    comprador). Los permisos solo se aplican a los roles de tipo panel. Hay un
    rol de sistema por tipo; el de Administrador tiene siempre todos los permisos.
    """

    TIPOS = (
        ("admin", "Panel de administración"),
        ("agronomo", "Agrónomo"),
        ("productor", "Productor"),
        ("comprador", "Comprador"),
    )

    nombre = models.CharField(max_length=60, unique=True)
    descripcion = models.CharField("descripción", max_length=200, blank=True)
    tipo = models.CharField("tipo de cuenta", max_length=12, choices=TIPOS)
    permisos = models.JSONField(default=list, blank=True)
    sistema = models.BooleanField(default=False, editable=False)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "rol"
        verbose_name_plural = "roles"
        ordering = ["-sistema", "tipo", "nombre"]

    def __str__(self):
        return self.nombre

    @property
    def es_admin_total(self):
        return self.sistema and self.tipo == "admin"

    @property
    def permisos_efectivos(self):
        if self.es_admin_total:
            return set(CODIGOS_PERMISOS)
        if self.tipo != "admin":
            return set()
        return set(self.permisos or []) & CODIGOS_PERMISOS

    @classmethod
    def de_sistema(cls, tipo):
        return cls.objects.filter(sistema=True, tipo=tipo).first()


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
    rol_asignado = models.ForeignKey(
        RolUsuario,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="usuarios",
        verbose_name="rol",
        help_text="Vacío = el rol de sistema de su tipo de cuenta.",
    )
    # Foto de perfil: se guarda recortada en cuadrado y reducida (ver PerfilFotoForm).
    foto = models.ImageField("foto de perfil", upload_to="perfiles/", blank=True)

    class Meta:
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"

    def __str__(self):
        return self.get_full_name() or self.username

    def save(self, *args, **kwargs):
        # El tipo de cuenta siempre sigue al rol asignado.
        if self.rol_asignado_id and self.rol_asignado.tipo != self.rol:
            self.rol = self.rol_asignado.tipo
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {"rol"}
        super().save(*args, **kwargs)

    @property
    def iniciales(self):
        nombre = self.get_full_name() or self.username
        letras = "".join(p[0] for p in nombre.split()[:2] if p).upper()
        return letras or self.username[:2].upper()

    @property
    def rol_efectivo(self):
        if self.rol_asignado_id:
            return self.rol_asignado
        return RolUsuario.de_sistema(self.rol)

    @property
    def permisos(self):
        """Códigos de permisos del panel que tiene esta persona (se calcula una vez)."""
        if not hasattr(self, "_permisos"):
            if self.is_superuser:
                self._permisos = set(CODIGOS_PERMISOS)
            elif self.rol != self.Rol.ADMIN:
                self._permisos = set()
            else:
                r = self.rol_efectivo
                self._permisos = r.permisos_efectivos if r else set(CODIGOS_PERMISOS)
        return self._permisos

    def tiene_permiso(self, codigo):
        return codigo in self.permisos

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
