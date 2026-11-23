"""
Textos editables de AgroValle.

# EDITABLE: Cambia aquí el texto de Misión, Visión y portada sin afectar el diseño
#
# - Solo cambie el texto que está entre comillas.
# - Guarde el archivo y reinicie el servidor (o vuelva a desplegar) para ver el cambio.
# - Un dato de contacto vacío ("") no se muestra en la página.
# - Las plantillas leen estos textos como {{ sitio.portada.titulo }}, {{ sitio.mision }}, etc.
#   (se cargan en todas las páginas con el procesador de contexto `contenido` de abajo).
"""

SITIO = {
    # ------------------------------------------------------------------
    # EDITABLE: Nombre y lema (cabecera y pie de página)
    # ------------------------------------------------------------------
    "nombre": "AgroValle",
    "lema": "Sistema agropecuario de Vallegrande",

    # ------------------------------------------------------------------
    # EDITABLE: Portada (héroe, lo primero que se ve en la página de inicio)
    # ------------------------------------------------------------------
    "portada": {
        "titulo": "Cultivemos mejor en Vallegrande",
        "subtitulo": (
            "Calendario de cultivo paso a paso, asesoría de agrónomos de la universidad "
            "y un lugar para ofrecer su cosecha, todo desde su celular."
        ),
        "boton_registro": "Registrarme como productor",
        "boton_entrar": "Ya tengo cuenta",
        "boton_inicio": "Ir a mi inicio",
    },

    # ------------------------------------------------------------------
    # EDITABLE: Cómo funciona (3 pilares; conviene mantener 3 para que la grilla quede pareja)
    # ------------------------------------------------------------------
    "como_funciona": {
        "titulo": "Cómo funciona AgroValle",
        "pilares": [
            {
                "titulo": "Planifique su siembra",
                "texto": (
                    "Elija su cultivo y reciba un calendario paso a paso, con fechas "
                    "ajustadas a su siembra y recordatorios en el celular."
                ),
                "icono": "brote",
            },
            {
                "titulo": "Reciba guía agronómica",
                "texto": (
                    "Consulte con fotos a los agrónomos de la universidad y reciba "
                    "alertas de heladas, granizo y plagas de su zona."
                ),
                "icono": "chat",
            },
            {
                "titulo": "Ofrezca su cosecha",
                "texto": (
                    "Muy pronto podrá publicar su producción y los compradores le "
                    "escribirán directo por WhatsApp."
                ),
                "icono": "canasta",
            },
        ],
    },

    # ------------------------------------------------------------------
    # EDITABLE: Misión y Visión (ideal: 35 a 55 palabras cada una, para que
    # las dos tarjetas queden del mismo alto)
    # ------------------------------------------------------------------
    "identidad_titulo": "Quiénes somos",
    "mision": (
        "Acompañar a cada productor de Vallegrande en su campo, con un calendario de "
        "cultivo claro, la asesoría de agrónomos de la universidad y avisos a tiempo "
        "sobre heladas y plagas, para que siembre con más seguridad, pierda menos y "
        "venda mejor su cosecha."
    ),
    "vision": (
        "Ser la herramienta de confianza de las familias productoras de Vallegrande: "
        "un lugar donde el saber del campo y el de la universidad se encuentran, donde "
        "cada cosecha se planifica con datos y donde productores y compradores se "
        "conectan de forma directa y justa."
    ),

    # ------------------------------------------------------------------
    # EDITABLE: Datos institucionales y de contacto (pie de página)
    # Deje "" en los datos que no quiera mostrar.
    # ------------------------------------------------------------------
    "contacto": {
        "institucion": "Universidad – Carrera de Agropecuaria",
        "lugar": "Vallegrande, Santa Cruz, Bolivia",
        "telefono": "",   # ej. "+591 3 942 0000"
        "whatsapp": "",   # solo números con código de país, ej. "59170000000"
        "correo": "",     # ej. "agrovalle@universidad.edu.bo"
        "horario": "",    # ej. "Lunes a viernes, 8:00 a 16:00"
    },
}


def contenido(request):
    """Pone SITIO a disposición de todas las plantillas como `sitio`."""
    return {"sitio": SITIO}
