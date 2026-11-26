"""
Textos editables de AgroValle.

# EDITABLE: Cambia aquí el texto de Misión, Visión y portada sin afectar el diseño
#
# - Solo cambie el texto que está entre comillas.
# - Guarde el archivo y reinicie el servidor (o vuelva a desplegar) para ver el cambio.
# - Un dato de contacto vacío ("") no se muestra en la página.
# - Las plantillas leen estos textos como {{ sitio.portada.titulo }}, {{ sitio.mision }}, etc.
#
# El administrador también puede cambiar el título y subtítulo de la portada, la
# Misión y la Visión desde la web (botón "Editar textos" en la sección Nosotros).
# Esos cambios se guardan en la base de datos y tienen prioridad sobre este
# archivo; el botón "Restaurar" vuelve a los textos de aquí.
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
    # EDITABLE: Cómo funciona (3 pasos; conviene mantener 3 para que la grilla quede pareja)
    # ------------------------------------------------------------------
    "como_funciona": {
        "etiqueta": "Paso a paso",
        "titulo": "Cómo funciona AgroValle",
        "pilares": [
            {
                "titulo": "Planifique su siembra",
                "texto": (
                    "Elija su cultivo y reciba un calendario con fechas ajustadas a su "
                    "siembra y recordatorios en el celular."
                ),
                "icono": "brote",
            },
            {
                "titulo": "Reciba guía agronómica",
                "texto": (
                    "Consulte con fotos a los agrónomos de la universidad y reciba "
                    "alertas de heladas, granizo y plagas."
                ),
                "icono": "chat",
            },
            {
                "titulo": "Ofrezca su cosecha",
                "texto": (
                    "Publique su producción y los compradores le escriben directo "
                    "por WhatsApp, sin intermediarios."
                ),
                "icono": "canasta",
            },
        ],
    },

    # ------------------------------------------------------------------
    # EDITABLE: Encabezados de las secciones Cultivos y Ofertas
    # ------------------------------------------------------------------
    "cultivos": {
        "etiqueta": "Calendario agronómico",
        "titulo": "Cultivos de la región",
        "subtitulo": "Elija un cultivo y vea en qué fechas le toca cada etapa según su día de siembra.",
    },
    "ofertas": {
        "etiqueta": "Mercado",
        "titulo": "Ofertas de cosecha en Vallegrande",
        "boton_publicar": "+ Publicar mi cosecha",
    },

    # ------------------------------------------------------------------
    # EDITABLE: Mercado. La portada solo explica cómo funciona (sin productos);
    # las ofertas y pedidos se ven en la página /ofertas/ (sin iniciar sesión).
    # ------------------------------------------------------------------
    "mercado": {
        "etiqueta": "Mercado de Vallegrande",
        "titulo": "Su cosecha, frente a quienes la compran",
        "texto": (
            "En AgroValle también puede ofrecer su producto para que los compradores lo vean, "
            "y revisar qué están buscando mayoristas y acopiadores. El contacto es directo "
            "por WhatsApp, sin intermediarios."
        ),
        "vende_titulo": "Productores venden",
        "vende_texto": (
            "Publique qué cosecha tiene, cuánto y a qué precio de referencia. "
            "Los compradores le escriben a su WhatsApp."
        ),
        "busca_titulo": "Compradores buscan",
        "busca_texto": (
            "Mayoristas y acopiadores publican lo que necesitan y en qué plazo. "
            "Usted les ofrece su cosecha con un toque."
        ),
        "boton": "Ver el mercado",
        "nota": "Puede mirar las ofertas y pedidos sin crear una cuenta.",
        "titulo_pagina": "Mercado de Vallegrande",
        "boton_pedido": "+ Publicar pedido de compra",
        # Zonas para los pedidos de compra y el filtro del mercado
        "zonas": [
            "Vallegrande Centro", "Guadalupe", "Mataral", "Postrervalle",
            "El Trigal", "El Bello", "Santa Cruz (Abasto)",
        ],
    },

    # ------------------------------------------------------------------
    # EDITABLE: Misión y Visión (ideal: 40 a 55 palabras cada una, para que
    # las dos tarjetas queden del mismo alto)
    # ------------------------------------------------------------------
    "identidad_titulo": "Nuestra identidad",
    "mision": (
        "Impulsar la productividad y rentabilidad de los agricultores de Vallegrande "
        "mediante calendarios técnicos personalizados, acompañamiento agronómico "
        "universitario y conexión directa con mercados locales sin intermediarios "
        "innecesarios."
    ),
    "vision": (
        "Consolidarnos como la plataforma digital agrícola de referencia en los Valles "
        "Cruceños, integrando conocimiento técnico y tecnología accesible desde el "
        "celular para fortalecer la seguridad alimentaria y el desarrollo rural "
        "sostenible."
    ),

    # ------------------------------------------------------------------
    # EDITABLE: Datos institucionales y de contacto (pie de página)
    # Deje "" en los datos que no quiera mostrar.
    # ------------------------------------------------------------------
    "contacto": {
        "institucion": "Facultad Integral de los Valles Cruceños",
        "soporte": "Con el soporte técnico de la",
        "lugar": "Vallegrande, Santa Cruz - Bolivia",
        "telefono": "",   # ej. "+591 3 942 0000"
        "whatsapp": "",   # solo números con código de país, ej. "59170000000"
        "correo": "",     # ej. "agrovalle@universidad.edu.bo"
        "horario": "",    # ej. "Lunes a viernes, 8:00 a 16:00"
    },

    # ------------------------------------------------------------------
    # Clima en vivo (portada). Coordenadas de Vallegrande para Open-Meteo.
    # ------------------------------------------------------------------
    "clima": {
        "lugar": "Vallegrande",
        "latitud": -18.4897,
        "longitud": -64.1064,
    },
}
