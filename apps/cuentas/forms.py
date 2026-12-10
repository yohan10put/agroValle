import re

from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm

from apps.catalogo.models import Comunidad, Departamento, Provincia, Zona

from .models import CODIGOS_PERMISOS, RolUsuario, Usuario

AYUDA_CONTRASENA = "Mínimo 8 caracteres. Que no sea solo números ni se parezca a su nombre o celular."


class ContrasenaSeguraMixin:
    """Aplica a la contraseña las reglas de AUTH_PASSWORD_VALIDATORS (config/settings.py)."""

    def clean_password(self):
        password = self.cleaned_data.get("password")
        if not password:
            return password
        datos = self.cleaned_data
        base = getattr(self, "instance", None)
        # Usuario sin guardar, solo para comparar la contraseña con sus datos.
        usuario = Usuario(
            username=datos.get("username") or datos.get("telefono") or getattr(base, "username", ""),
            first_name=datos.get("first_name") or getattr(base, "first_name", ""),
            last_name=datos.get("last_name") or getattr(base, "last_name", ""),
            email=datos.get("email") or getattr(base, "email", ""),
        )
        password_validation.validate_password(password, usuario)
        return password


SOLO_LETRAS_DE_TELEFONO = re.compile(r"[^\d\s+\-().]")
PATRON_TELEFONO = r"[0-9 +\-().]*"  # para el atributo pattern del HTML


def normalizar_celular(valor):
    if SOLO_LETRAS_DE_TELEFONO.search(valor or ""):
        raise forms.ValidationError("El celular solo lleva números, sin letras.")
    digitos = re.sub(r"\D", "", valor or "")
    if digitos.startswith("591") and len(digitos) == 11:
        digitos = digitos[3:]
    if len(digitos) != 8 or digitos[0] not in "67":
        raise forms.ValidationError("Escriba un número de celular de 8 dígitos (empieza con 6 o 7).")
    return digitos


def telefono_opcional(valor):
    """Teléfono que puede quedar vacío: solo números (se aceptan espacios, guiones y +)."""
    valor = (valor or "").strip()
    if not valor:
        return ""
    if SOLO_LETRAS_DE_TELEFONO.search(valor):
        raise forms.ValidationError("El celular solo lleva números, sin letras.")
    digitos = re.sub(r"\D", "", valor)
    if not 7 <= len(digitos) <= 12:
        raise forms.ValidationError("Revise el número: debe tener entre 7 y 12 cifras.")
    return digitos


CAMPO_TELEFONO = forms.TextInput(attrs={"inputmode": "tel", "pattern": PATRON_TELEFONO, "autocomplete": "tel"})


class TelefonoOpcionalMixin:
    """Para formularios del modelo Usuario con el campo `telefono` (vacío o solo números)."""

    def clean_telefono(self):
        return telefono_opcional(self.cleaned_data.get("telefono"))


class EntrarForm(AuthenticationForm):
    username = forms.CharField(
        label="Celular o usuario",
        widget=forms.TextInput(attrs={"autofocus": True, "inputmode": "tel", "autocomplete": "username", "data-acepta-letras": True}),
    )

    def clean_username(self):
        valor = self.cleaned_data["username"].strip()
        try:
            return normalizar_celular(valor)
        except forms.ValidationError:
            return valor  # agrónomos y admin usan nombre de usuario


class RegistroProductorForm(ContrasenaSeguraMixin, forms.Form):
    """Sirve para el autoregistro y para el registro que hace el agrónomo en campo."""

    first_name = forms.CharField(label="Nombre", max_length=60)
    last_name = forms.CharField(label="Apellidos", max_length=80)
    telefono = forms.CharField(label="Celular (WhatsApp)", widget=CAMPO_TELEFONO)
    comunidad = forms.ModelChoiceField(label="Comunidad", queryset=Comunidad.disponibles())
    password = forms.CharField(
        label="Contraseña", widget=forms.PasswordInput, help_text=AYUDA_CONTRASENA
    )
    # Parcela inicial opcional (agiliza el registro en campo)
    parcela_nombre = forms.CharField(label="Nombre de la parcela", required=False, max_length=80)
    parcela_superficie = forms.DecimalField(
        label="Superficie de la parcela (ha)", required=False, min_value=0.01, max_digits=8, decimal_places=2,
        widget=forms.NumberInput(attrs={"step": "0.01", "min": "0.01", "inputmode": "decimal"}),
    )

    def __init__(self, *args, **kwargs):
        from apps.catalogo.lugares import campo_comunidad

        super().__init__(*args, **kwargs)
        campo_comunidad(self.fields["comunidad"])
        self.fields["comunidad"].label = "¿Dónde vive y cultiva?"
        self.fields["comunidad"].empty_label = "Elija su comunidad"

    def clean_telefono(self):
        cel = normalizar_celular(self.cleaned_data["telefono"])
        if Usuario.objects.filter(username=cel).exists():
            raise forms.ValidationError("Ya existe una cuenta con este celular.")
        return cel

    def clean(self):
        datos = super().clean()
        if bool(datos.get("parcela_nombre")) != bool(datos.get("parcela_superficie")):
            raise forms.ValidationError("Para registrar la parcela escriba el nombre y la superficie.")
        return datos

    def guardar(self, registrado_por=None):
        from apps.ciclos.models import Parcela

        d = self.cleaned_data
        u = Usuario(
            username=d["telefono"],
            telefono=d["telefono"],
            first_name=d["first_name"].strip(),
            last_name=d["last_name"].strip(),
            comunidad=d["comunidad"],
            rol=Usuario.Rol.PRODUCTOR,
            registrado_por=registrado_por,
        )
        if registrado_por and registrado_por.es_agronomo:
            u.agronomo = registrado_por
        u.asignar_agronomo_por_zona()
        u.set_password(d["password"])
        u.save()
        if d.get("parcela_nombre"):
            Parcela.objects.create(
                productor=u,
                nombre=d["parcela_nombre"],
                comunidad=d["comunidad"],
                superficie_ha=d["parcela_superficie"],
            )
        return u


class AgronomoForm(TelefonoOpcionalMixin, ContrasenaSeguraMixin, forms.ModelForm):
    password = forms.CharField(label="Contraseña inicial", widget=forms.PasswordInput, help_text=AYUDA_CONTRASENA)

    class Meta:
        model = Usuario
        fields = ["username", "first_name", "last_name", "telefono", "email"]
        labels = {"username": "Usuario (para iniciar sesión)", "email": "Correo"}
        widgets = {"telefono": CAMPO_TELEFONO}
        help_texts = {"username": ""}

    field_order = ["first_name", "last_name", "username", "telefono", "email", "password"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["first_name"].required = True

    def save(self, commit=True):
        u = super().save(commit=False)
        u.rol = Usuario.Rol.AGRONOMO
        u.set_password(self.cleaned_data["password"])
        if commit:
            u.save()
        return u


class AgronomoEditarForm(TelefonoOpcionalMixin, ContrasenaSeguraMixin, forms.ModelForm):
    """Corregir los datos de un agrónomo. La contraseña solo cambia si se escribe una nueva."""

    password = forms.CharField(
        label="Nueva contraseña",
        required=False,
        widget=forms.PasswordInput,
        help_text="Déjela vacía para mantener la actual. " + AYUDA_CONTRASENA,
    )

    class Meta:
        model = Usuario
        fields = ["first_name", "last_name", "username", "telefono", "email"]
        labels = {"username": "Usuario (para iniciar sesión)", "email": "Correo"}
        widgets = {"telefono": CAMPO_TELEFONO}
        help_texts = {"username": ""}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["first_name"].required = True

    def save(self, commit=True):
        u = super().save(commit=False)
        if self.cleaned_data.get("password"):
            u.set_password(self.cleaned_data["password"])
        if commit:
            u.save()
        return u


class AsignarAgronomoForm(forms.ModelForm):
    class Meta:
        model = Usuario
        fields = ["agronomo"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["agronomo"].queryset = Usuario.objects.filter(rol=Usuario.Rol.AGRONOMO, is_active=True)
        self.fields["agronomo"].required = False


class ZonaAgronomoForm(forms.ModelForm):
    """Municipio (en el código, «zona»): nombre, provincia y agrónomo responsable."""

    aplicar_existentes = forms.BooleanField(
        label="Asignarlo también a los productores ya registrados", required=False
    )

    class Meta:
        model = Zona
        fields = ["nombre", "provincia", "agronomo"]
        labels = {"nombre": "Nombre del municipio"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["agronomo"].queryset = Usuario.objects.filter(rol=Usuario.Rol.AGRONOMO, is_active=True)
        self.fields["provincia"].queryset = Provincia.objects.select_related("departamento")
        self.fields["provincia"].label_from_instance = lambda p: f"{p.nombre} ({p.departamento})"
        self.fields["provincia"].empty_label = "Sin provincia"
        self.fields["agronomo"].help_text = "Los productores nuevos de este municipio se asignan a este agrónomo."
        if self.instance.pk and self.instance.provincia_id:
            # Un municipio ya ubicado no cambia de provincia desde aquí.
            del self.fields["provincia"]


class DepartamentoForm(forms.ModelForm):
    class Meta:
        model = Departamento
        fields = ["nombre"]
        labels = {"nombre": "Nombre del departamento"}


class ProvinciaForm(forms.ModelForm):
    class Meta:
        model = Provincia
        fields = ["nombre", "departamento"]
        labels = {"nombre": "Nombre de la provincia"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["departamento"].empty_label = None


class RegistroCompradorForm(ContrasenaSeguraMixin, forms.Form):
    """Registro simple del comprador: solo para ver el contacto de los productores."""

    first_name = forms.CharField(label="Nombre", max_length=60)
    last_name = forms.CharField(label="Apellidos", max_length=80, required=False)
    telefono = forms.CharField(label="Celular (WhatsApp)", widget=CAMPO_TELEFONO)
    password = forms.CharField(
        label="Contraseña", widget=forms.PasswordInput, help_text=AYUDA_CONTRASENA
    )

    def clean_telefono(self):
        cel = normalizar_celular(self.cleaned_data["telefono"])
        if Usuario.objects.filter(username=cel).exists():
            raise forms.ValidationError("Ya existe una cuenta con este celular. Use “Entrar”.")
        return cel

    def guardar(self):
        d = self.cleaned_data
        u = Usuario(
            username=d["telefono"],
            telefono=d["telefono"],
            first_name=d["first_name"].strip(),
            last_name=d["last_name"].strip(),
            rol=Usuario.Rol.COMPRADOR,
        )
        u.set_password(d["password"])
        u.save()
        return u


class ComunidadForm(forms.ModelForm):
    """Crear o renombrar una comunidad; también permite pasarla a otro municipio."""

    class Meta:
        model = Comunidad
        fields = ["nombre", "zona"]
        labels = {"nombre": "Nombre de la comunidad", "zona": "Municipio"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        zonas = Zona.objects.filter(activa=True)
        if self.instance.pk:
            zonas = zonas | Zona.objects.filter(pk=self.instance.zona_id)
        self.fields["zona"].queryset = zonas.distinct()
        self.fields["zona"].empty_label = None


class PerfilDatosForm(forms.ModelForm):
    """Nombre y apellido que se muestran en el sistema (no cambia el usuario para entrar)."""

    class Meta:
        model = Usuario
        fields = ["first_name", "last_name"]
        labels = {"first_name": "Nombre", "last_name": "Apellido"}
        widgets = {
            "first_name": forms.TextInput(attrs={"autocomplete": "given-name"}),
            "last_name": forms.TextInput(attrs={"autocomplete": "family-name"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["first_name"].required = True

    def clean_first_name(self):
        return " ".join(self.cleaned_data["first_name"].split())

    def clean_last_name(self):
        return " ".join(self.cleaned_data["last_name"].split())


class PerfilFotoForm(forms.Form):
    """Sube una foto de perfil: se recorta en cuadrado (centro) y se reduce a 400 px."""

    MAX_MB = 5
    LADO = 400

    foto = forms.ImageField(
        label="Nueva foto",
        widget=forms.FileInput(attrs={"accept": "image/*", "class": "perfil-input"}),
        help_text="JPG o PNG, hasta 5 MB. Se recorta en cuadrado.",
    )

    def clean_foto(self):
        f = self.cleaned_data["foto"]
        if f.size > self.MAX_MB * 1024 * 1024:
            raise forms.ValidationError(f"La foto pesa más de {self.MAX_MB} MB. Elija una más liviana.")
        return f

    def guardar(self, usuario):
        import uuid
        from io import BytesIO

        from django.core.files.base import ContentFile
        from PIL import Image, ImageOps

        f = self.cleaned_data["foto"]
        f.seek(0)
        im = ImageOps.exif_transpose(Image.open(f)).convert("RGB")
        im = ImageOps.fit(im, (self.LADO, self.LADO), Image.Resampling.LANCZOS)
        buf = BytesIO()
        im.save(buf, "JPEG", quality=85, optimize=True)

        anterior = usuario.foto.name if usuario.foto else ""
        usuario.foto.save(f"perfil-{usuario.pk}-{uuid.uuid4().hex[:8]}.jpg", ContentFile(buf.getvalue()), save=False)
        usuario.save(update_fields=["foto"])
        if anterior:
            usuario.foto.storage.delete(anterior)
        return usuario


class RolForm(forms.ModelForm):
    """Crear o editar un rol: solo Administrador o Agrónomo, con los permisos de su tipo.

    En los roles de sistema solo cambia la descripción.
    """

    TIPOS_NUEVOS = (("admin", "Administrador"), ("agronomo", "Agrónomo"))

    class Meta:
        model = RolUsuario
        fields = ["nombre", "descripcion", "tipo"]
        labels = {"tipo": "Es un rol de"}
        help_texts = {"tipo": "Recibe todos los permisos de ese tipo de cuenta."}
        widgets = {"descripcion": forms.Textarea(attrs={"rows": 3, "maxlength": 200})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        r = self.instance
        if not r.sistema:
            self.fields["tipo"].choices = self.TIPOS_NUEVOS
        if r.pk:
            if r.sistema:
                for campo in ("nombre", "tipo"):
                    self.fields[campo].disabled = True
            elif r.usuarios.exists():
                self.fields["tipo"].disabled = True
                self.fields["tipo"].help_text = "No se puede cambiar el tipo mientras el rol tenga personas."

    def clean_nombre(self):
        nombre = " ".join(self.cleaned_data["nombre"].split())
        if RolUsuario.objects.filter(nombre__iexact=nombre).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Ya existe un rol con ese nombre.")
        return nombre

    def save(self, commit=True):
        r = super().save(commit=False)
        # Los permisos los da el tipo (ver RolUsuario.permisos_efectivos).
        r.permisos = sorted(CODIGOS_PERMISOS) if r.tipo == "admin" else []
        if commit:
            r.save()
        return r


class CuentaConRolForm(TelefonoOpcionalMixin, ContrasenaSeguraMixin, forms.ModelForm):
    """Crear la cuenta de una persona directamente con un rol."""

    password = forms.CharField(label="Contraseña inicial", widget=forms.PasswordInput, help_text=AYUDA_CONTRASENA)

    class Meta:
        model = Usuario
        fields = ["first_name", "last_name", "username", "telefono"]
        labels = {"first_name": "Nombre", "last_name": "Apellido", "username": "Usuario (para iniciar sesión)"}
        widgets = {"telefono": CAMPO_TELEFONO}
        help_texts = {"username": ""}

    def __init__(self, *args, rol, **kwargs):
        super().__init__(*args, **kwargs)
        self.rol = rol
        self.fields["first_name"].required = True

    def save(self, commit=True):
        u = super().save(commit=False)
        u.rol = self.rol.tipo
        u.rol_asignado = None if self.rol.sistema else self.rol
        u.set_password(self.cleaned_data["password"])
        if commit:
            u.save()
        return u
