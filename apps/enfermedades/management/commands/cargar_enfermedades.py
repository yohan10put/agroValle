"""Carga 38 enfermedades y plagas reales comunes en los Valles Cruceños (Bolivia).

Uso:
    python manage.py cargar_enfermedades
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.catalogo.models import Cultivo
from apps.enfermedades.models import Enfermedad

OBSOLETAS = (
    "pudricion-blanda-nematodos-zanahoria",
    "antracnosis-pepino",
    "podredumbre-blanca-esclerotinia-zanahoria",
)

ENFERMEDADES = [
    # =========================================================================
    # PAPA (4)
    # =========================================================================
    {
        "cultivo": "Papa",
        "slug": "tizon-tardio-papa",
        "nombre": "Tizón tardío (Q'aspa o rancha)",
        "nombre_cientifico": "Phytophthora infestans",
        "tipo": Enfermedad.Tipo.HONGO,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.75, "amarillo": 0.25, "blanco": 0.25, "oxido": 0.15, "textura": 0.70},
        "descripcion": (
            "Manchas irregulares de color verde oscuro a café negruzco en los bordes de las hojas, "
            "que avanzan rápidamente hacia el centro. En mañanas con neblina o tras la lluvia aparece un "
            "moho blanquecino fino en el envés de la hoja. También oscurece tallos y provoca pudrición "
            "café firme debajo de la piel del tubérculo."
        ),
        "como_afecta": (
            "Es la enfermedad más destructiva de la papa en zonas húmedas y frescas (12 a 20 °C). "
            "Puede secar por completo el follaje en menos de una semana, cortar el llenado de los "
            "tubérculos y causar pudriciones severas en campo y almacenamiento (pérdidas de 50 % a 100 %)."
        ),
        "como_combatir": (
            "• Usar tubérculo-semilla sano y certificado.\n"
            "• Realizar un buen aporque alto para proteger los tubérculos de esporas arrastradas por la lluvia.\n"
            "• Evitar riegos excesivos o al atardecer en días nublados.\n"
            "• Eliminar plantas voluntarias y rastrojos infectados fuera de la parcela.\n"
            "• Monitorear cada 3 a 4 días desde los 40 días; ante los primeros síntomas o alertas de humedad, "
            "consultar al agrónomo para aplicar fungicidas preventivos o sistémicos rotando ingredientes activos."
        ),
    },
    {
        "cultivo": "Papa",
        "slug": "pudricion-seca-fusarium-papa",
        "nombre": "Pudrición seca y marchitez por Fusarium",
        "nombre_cientifico": "Fusarium spp.",
        "tipo": Enfermedad.Tipo.HONGO,
        "gravedad": Enfermedad.Gravedad.MEDIA,
        "parte_afectada": Enfermedad.Parte.RAIZ,
        "perfil_visual": {"oscuro": 0.55, "amarillo": 0.30, "blanco": 0.55, "oxido": 0.35, "textura": 0.55},
        "descripcion": (
            "En campo causa amarillamiento de las hojas inferiores y marchitez durante las horas de sol; "
            "al cortar la base del tallo se observa un anillo vascular marrón. En los tubérculos almacenados "
            "forma áreas hundidas oscuras, arrugadas en anillos concéntricos y con polvo blanco o rosado."
        ),
        "como_afecta": (
            "Disminuye el vigor y el rendimiento en planta y deteriora la papa guardada para semilla o venta, "
            "reduciendo el porcentaje de brotación en la siguiente siembra."
        ),
        "como_combatir": (
            "• Seleccionar y desinfectar la semilla antes de sembrar; descartar todo tubérculo con cortes o "
            "pudrición.\n"
            "• Evitar golpes y heridas al momento de la cosecha y el embolsado.\n"
            "• Rotar la parcela con maíz u otros cultivos no solanáceos durante 2 a 3 años.\n"
            "• Curar la piel cortando el follaje 10–15 días antes de cosechar y almacenar en lugar fresco, oscuro y "
            "ventilado."
        ),
    },
    {
        "cultivo": "Papa",
        "slug": "sarna-comun-papa",
        "nombre": "Sarna común de la papa",
        "nombre_cientifico": "Streptomyces scabies",
        "tipo": Enfermedad.Tipo.BACTERIA,
        "gravedad": Enfermedad.Gravedad.MEDIA,
        "parte_afectada": Enfermedad.Parte.RAIZ,
        "perfil_visual": {"oscuro": 0.45, "amarillo": 0.15, "blanco": 0.05, "oxido": 0.65, "textura": 0.75},
        "descripcion": (
            "Lesiones ásperas y corchosas de color marrón claro a oscuro sobre la piel del tubérculo, "
            "que pueden ser superficiales, elevadas o hundidas con aspecto estrellado. No afecta el follaje."
        ),
        "como_afecta": (
            "Aunque no suele reducir mucho el peso total, deprecia fuertemente el precio comercial de la papa "
            "de mesa y facilita la entrada de hongos de pudrición en poscosecha."
        ),
        "como_combatir": (
            "• Mantener buena humedad del suelo durante el inicio de tuberización (primeras 4 a 6 semanas).\n"
            "• Evitar aplicar cal en exceso o estiércol fresco sin descomponer justo antes de plantar.\n"
            "• Usar semilla libre de costras y rotar cultivos por 3 años con gramíneas o abonos verdes."
        ),
    },
    {
        "cultivo": "Papa",
        "slug": "rizoctoniasis-costra-negra-papa",
        "nombre": "Rizoctoniasis o costra negra",
        "nombre_cientifico": "Rhizoctonia solani",
        "tipo": Enfermedad.Tipo.HONGO,
        "gravedad": Enfermedad.Gravedad.MEDIA,
        "parte_afectada": Enfermedad.Parte.TALLO,
        "perfil_visual": {"oscuro": 0.80, "amarillo": 0.20, "blanco": 0.10, "oxido": 0.30, "textura": 0.75},
        "descripcion": (
            "Sobre los tubérculos se observan costras duras de color negro o marrón muy oscuro que parecen "
            "tierra pegada que no sale al lavar. En brotes y tallos subterráneos forma chancros hundidos color "
            "café rojizo que estrangulan el tallo y enrollan hojas superiores."
        ),
        "como_afecta": (
            "Produce fallas en la emergencia, tallos débiles, tubérculos deformes o aéreos pequeños y "
            "baja calidad de semilla para el ciclo siguiente."
        ),
        "como_combatir": (
            "• Plantar tubérculo-semilla sano o tratado, y esperar suelo tibio (evitar siembra muy profunda en suelo "
            "frío).\n"
            "• Rotar con maíz, trigo o avena por al menos 2–3 años.\n"
            "• Cosechar sin demora una vez cortado el follaje para evitar que se formen más costras negras."
        ),
    },

    # =========================================================================
    # TOMATE (4)
    # =========================================================================
    {
        "cultivo": "Tomate",
        "slug": "tizon-tardio-tomate",
        "nombre": "Tizón tardío del tomate",
        "nombre_cientifico": "Phytophthora infestans",
        "tipo": Enfermedad.Tipo.HONGO,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.GENERAL,
        "perfil_visual": {"oscuro": 0.75, "amarillo": 0.20, "blanco": 0.25, "oxido": 0.25, "textura": 0.65},
        "descripcion": (
            "Manchas grandes, irregulares y de aspecto aceitoso, verde oscuro a café, en hojas y tallos. "
            "Con humedad aparece un moho blanco en el borde de la mancha por debajo de la hoja. "
            "En los frutos verdes forma manchas café, duras y grasosas."
        ),
        "como_afecta": (
            "Es el mismo organismo del tizón tardío de la papa. Con días frescos (12 a 22 °C), neblina o "
            "lluvia, puede quemar plantas enteras en pocos días y pudrir los frutos en la planta."
        ),
        "como_combatir": (
            "• No plantar tomate junto a parcelas de papa con tizón.\n"
            "• Regar al pie, sin mojar el follaje, y tutorar para ventilar.\n"
            "• Retirar y sacar de la parcela las hojas y frutos manchados.\n"
            "• En época de lluvias, consultar al agrónomo para un control preventivo."
        ),
    },
    {
        "cultivo": "Tomate",
        "slug": "tizon-temprano-tomate",
        "nombre": "Tizón temprano (Mancha concéntrica)",
        "nombre_cientifico": "Alternaria solani",
        "tipo": Enfermedad.Tipo.HONGO,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.70, "amarillo": 0.55, "blanco": 0.05, "oxido": 0.25, "textura": 0.80},
        "descripcion": (
            "Manchas circulares de color café oscuro a negro con anillos concéntricos bien marcados "
            "(aspecto de blanco de tiro) rodeadas de un halo amarillo, empezando por las hojas viejas de abajo. "
            "En tallos produce lesiones oscuras alargadas y en frutos provoca pudrición negra hundida cerca del cáliz."
        ),
        "como_afecta": (
            "Seca y hace caer las hojas desde la base hacia arriba, dejando los frutos expuestos al sol "
            "(golpe de sol) y reduciendo el tamaño, la cantidad de racimos cuajados y la calidad comercial."
        ),
        "como_combatir": (
            "• Podar y retirar las hojas bajas envejecidas o manchadas para mejorar la aireación.\n"
            "• Tutorar las plantas adecuadamente y regar por surco o goteo sin mojar el follaje.\n"
            "• Mantener buena nutrición (potasio y calcio equilibrados) y rotar cultivos.\n"
            "• Aplicar fungicidas preventivos (cúpricos u otros indicados por el agrónomo) tras lluvias o alta "
            "humedad."
        ),
    },
    {
        "cultivo": "Tomate",
        "slug": "marchitez-bacteriana-tomate",
        "nombre": "Marchitez bacteriana",
        "nombre_cientifico": "Ralstonia solanacearum",
        "tipo": Enfermedad.Tipo.BACTERIA,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.GENERAL,
        "perfil_visual": {"oscuro": 0.30, "amarillo": 0.45, "blanco": 0.10, "oxido": 0.10, "textura": 0.35},
        "descripcion": (
            "Marchitez rápida de las hojas jóvenes y brotes superiores mientras la planta aún está verde, "
            "que al principio se recupera en la noche y luego colapsa por completo. Al cortar la base del tallo "
            "se ve el centro marrón; si se sumerge en un vaso con agua limpia salen hilos blancos lechosos."
        ),
        "como_afecta": (
            "Bloquea los vasos por donde sube el agua y mata plantas enteras en plena floración o llenado de fruto. "
            "La bacteria sobrevive varios años en el suelo húmedo y se disemina con el agua de riego y herramientas."
        ),
        "como_combatir": (
            "• Usar plantines sanos de almácigos limpios y evitar suelos con antecedentes de marchitez.\n"
            "• Arrancar inmediatamente las plantas enfermas con tierra adherida y retirarlas del lote (no "
            "compostar).\n"
            "• Desinfectar tijeras y cuchillas de poda entre plantas o surcos con alcohol o lavandina diluida.\n"
            "• Mejorar el drenaje evitando encharcamientos y rotar con maíz o leguminosas durante al menos 3 años."
        ),
    },
    {
        "cultivo": "Tomate",
        "slug": "moho-gris-botrytis-tomate",
        "nombre": "Moho gris (Botrytis)",
        "nombre_cientifico": "Botrytis cinerea",
        "tipo": Enfermedad.Tipo.HONGO,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.FRUTO,
        "perfil_visual": {"oscuro": 0.35, "amarillo": 0.15, "blanco": 0.70, "oxido": 0.25, "textura": 0.55},
        "descripcion": (
            "Pudrición blanda acuosa en frutos, flores o heridas de poda en el tallo, cubierta rápidamente "
            "por un moho aterciopelado de color gris o ceniciento. En frutos verdes también deja pequeños anillos "
            "blanquecinos llamados 'mancha fantasma'."
        ),
        "como_afecta": (
            "Pudre racimos completos cuando hay lluvias, neblina o exceso de humedad en invernadero o cultivo denso, "
            "y continúa pudriendo tomates en cajas durante el traslado."
        ),
        "como_combatir": (
            "• Realizar podas de desbrote al ras del tallo en mañanas soleadas para que la herida cicatrice rápido.\n"
            "• Retirar flores viejas pegadas a los frutos y frutos podridos en bolsa cerrada.\n"
            "• Evitar exceso de humedad y mejorar la ventilación con deshoje moderado bajo el racimo.\n"
            "• Consultar al agrónomo para tratamientos específicos si persiste la humedad alta."
        ),
    },
    {
        "cultivo": "Tomate",
        "slug": "pudricion-apical-tomate",
        "nombre": "Pudrición apical o culo negro (Falta de calcio)",
        "nombre_cientifico": "Trastorno fisiológico (deficiencia localizada de Ca)",
        "tipo": Enfermedad.Tipo.OTRO,
        "gravedad": Enfermedad.Gravedad.MEDIA,
        "parte_afectada": Enfermedad.Parte.FRUTO,
        "perfil_visual": {"oscuro": 0.85, "amarillo": 0.10, "blanco": 0.05, "oxido": 0.35, "textura": 0.45},
        "descripcion": (
            "Mancha seca, firme, hundida y de color negro o marrón oscuro en la base inferior (extremo floral) "
            "del fruto verde o pintón. No es causada por un hongo al inicio, aunque luego pueden colonizarla."
        ),
        "como_afecta": (
            "Arruina los frutos de los primeros racimos (los más grandes y valiosos), haciéndolos no aptos "
            "para la venta en el mercado."
        ),
        "como_combatir": (
            "• Mantener riegos regulares y parejos: los cambios bruscos entre sequía y riego abundante impiden que "
            "el calcio llegue al fruto.\n"
            "• Evitar exceso de nitrógeno amoniacal o potasio sin calcio suficiente en el suelo.\n"
            "• Aplicar calcio foliar en los primeros racimos en crecimiento según recomendación del agrónomo."
        ),
    },

    # =========================================================================
    # PIMENTÓN (4)
    # =========================================================================
    {
        "cultivo": "Pimentón",
        "slug": "antracnosis-pimenton",
        "nombre": "Antracnosis del fruto",
        "nombre_cientifico": "Colletotrichum spp.",
        "tipo": Enfermedad.Tipo.HONGO,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.FRUTO,
        "perfil_visual": {"oscuro": 0.65, "amarillo": 0.15, "blanco": 0.10, "oxido": 0.65, "textura": 0.70},
        "descripcion": (
            "Lesiones circulares hundidas en frutos verdes o maduros que crecen formando anillos concéntricos. "
            "Con humedad alta aparecen masas húmedas de esporas de color anaranjado o salmón en el centro de la "
            "mancha."
        ),
        "como_afecta": (
            "Pudre los frutos directamente en la planta y continúa desarrollándose después de la cosecha en las "
            "cajas, "
            "provocando rechazo de compradores y pérdida directa de producción comercial."
        ),
        "como_combatir": (
            "• Recolectar y sacar de la parcela todos los frutos caídos o con manchas desde el primer brote.\n"
            "• Evitar el riego por aspersión y la salpicadura de tierra sobre los frutos bajos mediante tutorado o "
            "mulch.\n"
            "• Utilizar semilla sana o desinfectada y rotar con cultivos no solanáceos.\n"
            "• En época de lluvias, consultar al agrónomo para aplicaciones preventivas antes del cuajado y llenado."
        ),
    },
    {
        "cultivo": "Pimentón",
        "slug": "virosis-mosaico-pimenton",
        "nombre": "Virosis y encrespamiento foliar",
        "nombre_cientifico": "CMV / Begomovirus (transmitido por vectores)",
        "tipo": Enfermedad.Tipo.VIRUS,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.10, "amarillo": 0.80, "blanco": 0.10, "oxido": 0.05, "textura": 0.60},
        "descripcion": (
            "Hojas nuevas arrugadas, deformadas o enrolladas hacia arriba, con manchas en mosaico verde claro "
            "y amarillo. Las plantas afectadas quedan más bajas y con entrenudos cortos; suele haber pulgones o mosca "
            "blanca en el envés de los brotes."
        ),
        "como_afecta": (
            "Frena el desarrollo de la planta, provoca caída de flores y produce frutos pequeños, torcidos "
            "o con anillos y manchas irregulares sin valor en el mercado."
        ),
        "como_combatir": (
            "• No tiene cura una vez infectada la planta; la prevención es controlar los insectos transmisores.\n"
            "• Proteger los almácigos con malla antiáfidos y revisar los plantines antes del trasplante.\n"
            "• Instalar trampas pegajosas amarillas y controlar pulgones/mosca blanca desde el inicio con jabón "
            "potásico "
            "o tratamiento indicado por el agrónomo.\n"
            "• Eliminar malezas en los bordes del cultivo y arrancar plantas con síntomas tempranos para cortar el "
            "contagio."
        ),
    },
    {
        "cultivo": "Pimentón",
        "slug": "mancha-bacteriana-pimenton",
        "nombre": "Mancha bacteriana del pimentón",
        "nombre_cientifico": "Xanthomonas euvesicatoria",
        "tipo": Enfermedad.Tipo.BACTERIA,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.60, "amarillo": 0.65, "blanco": 0.05, "oxido": 0.15, "textura": 0.85},
        "descripcion": (
            "Pequeñas manchas acuosas de color verde oscuro que se vuelven café-negruzcas con halo amarillo "
            "en hojas jóvenes y viejas. Las hojas muy manchadas se amarillan por completo y caen. En frutos forma "
            "costras corchosas levantadas."
        ),
        "como_afecta": (
            "Defolia la planta rápidamente tras lluvias con viento o riego por aspersión, quemando frutos al sol "
            "y reduciendo drásticamente el volumen cosechable."
        ),
        "como_combatir": (
            "• Usar semilla certificada o desinfectada y plantines sanos.\n"
            "• No trabajar ni cosechar dentro del cultivo cuando el follaje está mojado para no esparcir la "
            "bacteria.\n"
            "• Evitar el riego por aspersión y eliminar rastrojos al finalizar el ciclo.\n"
            "• Consultar al agrónomo para tratamientos preventivos a base de cobre en etapas críticas."
        ),
    },
    {
        "cultivo": "Pimentón",
        "slug": "tristeza-phytophthora-pimenton",
        "nombre": "Tristeza o pudrición del cuello",
        "nombre_cientifico": "Phytophthora capsici",
        "tipo": Enfermedad.Tipo.HONGO,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.TALLO,
        "perfil_visual": {"oscuro": 0.75, "amarillo": 0.35, "blanco": 0.15, "oxido": 0.20, "textura": 0.45},
        "descripcion": (
            "Marchitez súbita de toda la planta sin que las hojas se pongan amarillas al principio (quedan colgadas "
            "como si faltara agua). Al revisar la base del tallo junto al suelo se observa un anillo negro o café "
            "oscuro "
            "hundido que pudre la corteza y las raíces."
        ),
        "como_afecta": (
            "Mata plantas adultas en pocos días, avanzando a lo largo de los surcos por donde corre el agua de riego "
            "o donde se acumula humedad en suelos pesados."
        ),
        "como_combatir": (
            "• Plantar sobre camellones o lomos altos para que el agua no toque directamente el cuello del tallo.\n"
            "• Controlar la lámina de riego evitando encharcamientos en partes bajas.\n"
            "• Arrancar plantas afectadas y no pasar agua de surcos enfermos a surcos sanos.\n"
            "• Rotar con cultivos no susceptibles (maíz, cebolla) y consultar al agrónomo para protección preventiva "
            "en riego."
        ),
    },

    # =========================================================================
    # MAÍZ (4)
    # =========================================================================
    {
        "cultivo": "Maíz",
        "slug": "carbon-comun-maiz",
        "nombre": "Carbón común del maíz (Buba)",
        "nombre_cientifico": "Ustilago maydis",
        "tipo": Enfermedad.Tipo.HONGO,
        "gravedad": Enfermedad.Gravedad.MEDIA,
        "parte_afectada": Enfermedad.Parte.FRUTO,
        "perfil_visual": {"oscuro": 0.65, "amarillo": 0.20, "blanco": 0.60, "oxido": 0.10, "textura": 0.65},
        "descripcion": (
            "Agallas o tumores carnosos de color blanco plateado que crecen en mazorcas, tallos, hojas o panojas. "
            "Al madurar, la cubierta se vuelve gris oscura, se rompe y libera gran cantidad de polvo negro."
        ),
        "como_afecta": (
            "Reemplaza y deforma los granos de la mazorca afectada, debilita la caña y reduce el rendimiento; "
            "aumenta tras granizadas, sequías seguidas de lluvia o heridas causadas por insectos."
        ),
        "como_combatir": (
            "• Cortar y retirar las agallas en bolsa cerrada antes de que se abran y suelten el polvo negro al "
            "suelo.\n"
            "• Controlar a tiempo al gusano cogollero y evitar golpear las plantas al aporcar.\n"
            "• Mantener fertilización balanceada sin exceso de nitrógeno.\n"
            "• Rotar cultivos y utilizar variedades adaptadas a la zona con buena cobertura de chala."
        ),
    },
    {
        "cultivo": "Maíz",
        "slug": "roya-comun-maiz",
        "nombre": "Roya común del maíz",
        "nombre_cientifico": "Puccinia sorghi",
        "tipo": Enfermedad.Tipo.HONGO,
        "gravedad": Enfermedad.Gravedad.MEDIA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.25, "amarillo": 0.30, "blanco": 0.05, "oxido": 0.90, "textura": 0.85},
        "descripcion": (
            "Pequeñas pústulas alargadas de color marrón rojizo o canela en ambas caras de la hoja, que al "
            "romperse sueltan un polvo similar al óxido. Con el avance del ciclo las pústulas se tornan casi negras."
        ),
        "como_afecta": (
            "Reduce el área verde de las hojas superiores encargadas del llenado del grano durante la floración "
            "(espigamiento), causando granos chuzos y menor peso de cosecha."
        ),
        "como_combatir": (
            "• Sembrar variedades tolerantes recomendadas para los valles.\n"
            "• Evitar densidades de siembra demasiado apretadas para permitir buena circulación de aire.\n"
            "• Vigilar desde los 45 días hasta floración; si las pústulas cubren las hojas cercanas a la mazorca, "
            "consultar al agrónomo para evaluar control oportuno."
        ),
    },
    {
        "cultivo": "Maíz",
        "slug": "tizon-foliar-maiz",
        "nombre": "Tizón foliar del maíz (Mancha alargada)",
        "nombre_cientifico": "Exserohilum turcicum",
        "tipo": Enfermedad.Tipo.HONGO,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.55, "amarillo": 0.35, "blanco": 0.10, "oxido": 0.40, "textura": 0.65},
        "descripcion": (
            "Lesiones largas y angostas en forma de cigarro (de 3 a 15 cm), de color gris verdoso al inicio "
            "y luego marrón pajizo, que avanzan desde las hojas bajas hacia las superiores."
        ),
        "como_afecta": (
            "Si alcanza la hoja de la mazorca antes o durante el llenado de grano en temporadas frescas y húmedas, "
            "puede reducir el rendimiento entre 20 % y 50 % y predisponer al acame (caída de cañas)."
        ),
        "como_combatir": (
            "• Elegir híbridos o variedades locales con tolerancia foliar.\n"
            "• Rotar cultivos e incorporar o retirar los rastrojos de maíz al terminar la cosecha.\n"
            "• Evitar estrés nutricional y vigilar hojas basales antes de la floración."
        ),
    },
    {
        "cultivo": "Maíz",
        "slug": "pudricion-mazorca-fusarium-maiz",
        "nombre": "Pudrición rosada de mazorca",
        "nombre_cientifico": "Fusarium verticillioides",
        "tipo": Enfermedad.Tipo.HONGO,
        "gravedad": Enfermedad.Gravedad.MEDIA,
        "parte_afectada": Enfermedad.Parte.FRUTO,
        "perfil_visual": {"oscuro": 0.30, "amarillo": 0.35, "blanco": 0.70, "oxido": 0.45, "textura": 0.60},
        "descripcion": (
            "Moho algodonoso blanco a rosado que cubre grupos de granos, principalmente en la punta de la mazorca "
            "o alrededor de galerías dejadas por gusano mazorquero o aves. Los granos afectados presentan líneas "
            "blancas."
        ),
        "como_afecta": (
            "Pudre granos en campo y en troje, baja la germinación si se usa como semilla y puede generar "
            "micotoxinas dañinas para animales y consumo."
        ),
        "como_combatir": (
            "• Controlar plagas de la mazorca (gusano elotero) y usar variedades con buena cobertura de chala en la "
            "punta.\n"
            "• Cosechar a tiempo sin dejar mazorcas expuestas a lluvias tardías y secar bien el grano antes de "
            "almacenar.\n"
            "• Separar y descartar mazorcas con moho rosado durante el desgrane."
        ),
    },

    # =========================================================================
    # PEPINO (5: 3 enfermedades + 2 plagas clave en Valles Cruceños)
    # =========================================================================
    {
        "cultivo": "Pepino",
        "slug": "oidio-pepino",
        "nombre": "Oídio (Ceniza o polvo blanco)",
        "nombre_cientifico": "Podosphaera xanthii",
        "tipo": Enfermedad.Tipo.HONGO,
        "gravedad": Enfermedad.Gravedad.MEDIA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.05, "amarillo": 0.25, "blanco": 0.90, "oxido": 0.05, "textura": 0.50},
        "descripcion": (
            "Manchas circulares de polvo blanco harinoso sobre la cara superior de las hojas viejas, pecíolos "
            "y tallos. Al unirse cubren la hoja entera, que luego se torna amarilla, marrón y se seca."
        ),
        "como_afecta": (
            "Disminuye la fotosíntesis, debilita la planta y acorta el tiempo de cosecha; los frutos quedan más "
            "pequeños, mal formados y expuestos a quemaduras solares."
        ),
        "como_combatir": (
            "• Conducir las guías en espaldera (tutorado) y podar hojas basales envejecidas para ventilar.\n"
            "• Evitar excesos de nitrógeno que producen brotes demasiado tiernos.\n"
            "• Al detectar los primeros puntos blancos, consultar al agrónomo para aplicar azufre mojable "
            "(en horas frescas, nunca con calor intenso) o fungicidas autorizados."
        ),
    },
    {
        "cultivo": "Pepino",
        "slug": "mildiu-velloso-pepino",
        "nombre": "Mildiu velloso de las cucurbitáceas",
        "nombre_cientifico": "Pseudoperonospora cubensis",
        "tipo": Enfermedad.Tipo.HONGO,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.35, "amarillo": 0.85, "blanco": 0.20, "oxido": 0.20, "textura": 0.80},
        "descripcion": (
            "Manchas amarillas angulares en la cara superior de la hoja, claramente limitadas por las nervaduras "
            "(como un tablero irregular). Por debajo de la hoja aparece una vellosidad gris o violácea en mañanas "
            "húmedas."
        ),
        "como_afecta": (
            "Avanza con mucha rapidez en tiempo húmedo o con rocío nocturno, quemando las hojas del centro "
            "hacia las puntas y deteniendo el cuajado y engorde de los pepinos."
        ),
        "como_combatir": (
            "• Regar temprano por la mañana al pie de la planta (sin mojar las hojas).\n"
            "• Mantener buen distanciamiento entre plantas y tutorado aireado.\n"
            "• Eliminar restos de cultivo inmediatamente al terminar la cosecha.\n"
            "• Aplicar tratamientos preventivos recomendados por el agrónomo ante días nublados o lluviosos."
        ),
    },
    {
        "cultivo": "Pepino",
        "slug": "virosis-mosaico-pepino",
        "nombre": "Mosaico del pepino (Virosis)",
        "nombre_cientifico": "Cucumber mosaic virus (CMV)",
        "tipo": Enfermedad.Tipo.VIRUS,
        "gravedad": Enfermedad.Gravedad.MEDIA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.10, "amarillo": 0.80, "blanco": 0.10, "oxido": 0.05, "textura": 0.65},
        "descripcion": (
            "Hojas nuevas con parches irregulares verde claro y amarillo (mosaico), bordes rizados hacia abajo "
            "y crecimiento reducido. Los frutos pueden salir moteados, con verrugas o torcidos."
        ),
        "como_afecta": (
            "Acorta la vida productiva de la guía y genera pepinos deformes o amargos que no acepta el mercado."
        ),
        "como_combatir": (
            "• Controlar pulgones desde la emergencia y mantener los bordes de la parcela libres de malezas.\n"
            "• Arrancar de inmediato las plantas jóvenes con mosaico para evitar que los pulgones lo pasen al resto.\n"
            "• Lavar manos y herramientas después de tocar plantas sospechosas."
        ),
    },
    {
        "cultivo": "Pepino",
        "slug": "mosca-blanca-pepino",
        "nombre": "Mosca blanca del pepino",
        "nombre_cientifico": "Bemisia tabaci / Trialeurodes vaporariorum",
        "tipo": Enfermedad.Tipo.PLAGA,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.25, "amarillo": 0.45, "blanco": 0.70, "oxido": 0.10, "textura": 0.55},
        "descripcion": (
            "Diminutos insectos blancos alados en el envés de las hojas que vuelan en nube al mover la guía. "
            "Sus ninfas chupan savia y dejan melaza pegajosa sobre hojas y frutos donde crece negrilla oscura "
            "(fumagina)."
        ),
        "como_afecta": (
            "Explosiva en épocas secas de los valles de Mairana y Saipina; debilita el cultivo, mancha frutos "
            "y transmite virosis que detienen la producción."
        ),
        "como_combatir": (
            "• Instalar trampas pegajosas amarillas desde la emergencia para monitoreo y captura temprana.\n"
            "• Eliminar malezas hospederas alrededor del lote y restos de cultivos viejos.\n"
            "• Aplicar jabón potásico o aceites agrícolas en el envés, o rotar insecticidas selectivos según el "
            "agrónomo."
        ),
    },
    {
        "cultivo": "Pepino",
        "slug": "trips-pepino",
        "nombre": "Trips de las flores y brotes",
        "nombre_cientifico": "Frankliniella occidentalis",
        "tipo": Enfermedad.Tipo.PLAGA,
        "gravedad": Enfermedad.Gravedad.MEDIA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.20, "amarillo": 0.40, "blanco": 0.55, "oxido": 0.25, "textura": 0.70},
        "descripcion": (
            "Insectos diminutos alargados escondidos en flores y envés de hojas tiernas. Su raspado deja áreas "
            "plateadas o bronceadas en hojas y cicatrices corchosas en pepinos pequeños."
        ),
        "como_afecta": (
            "Provoca caída de flores, frutos curvos o marcados sin calidad comercial y puede transmitir virus."
        ),
        "como_combatir": (
            "• Colocar trampas adhesivas azules o amarillas a la altura de las flores.\n"
            "• Evitar sequía prolongada y controlar malezas en floración alrededor de la parcela.\n"
            "• Consultar al agrónomo para control biológico o rotaciones autorizadas si hay más de 3–5 trips por flor."
        ),
    },

    # =========================================================================
    # ZANAHORIA (5: 3 enfermedades + 2 plagas de Valles Cruceños)
    # =========================================================================
    {
        "cultivo": "Zanahoria",
        "slug": "tizon-foliar-zanahoria",
        "nombre": "Tizón foliar por Alternaria (Quema de hoja)",
        "nombre_cientifico": "Alternaria dauci",
        "tipo": Enfermedad.Tipo.HONGO,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.70, "amarillo": 0.50, "blanco": 0.05, "oxido": 0.25, "textura": 0.75},
        "descripcion": (
            "Manchas irregulares de color café oscuro a negro con borde amarillento en las puntas y folíolos "
            "de las hojas más viejas. Cuando las lesiones se juntan, la parte aérea se seca y luce quemada."
        ),
        "como_afecta": (
            "Al perderse el follaje antes de tiempo, la raíz no logra engrosar y queda delgada; además las hojas "
            "quebradizas se rompen al jalar en la cosecha, dificultando el arrancado manual."
        ),
        "como_combatir": (
            "• Usar semilla sana o tratada y evitar siembras demasiado densas.\n"
            "• Rotar al menos 2 años con cultivos que no sean zanahoria, apio o perejil.\n"
            "• Evitar riegos por aspersión al final de la tarde y mantener buen drenaje de camas.\n"
            "• Incorporar o retirar rastrojos tras cosechar y consultar al agrónomo si avanza en época húmeda."
        ),
    },
    {
        "cultivo": "Zanahoria",
        "slug": "pudricion-blanda-bacteriana-zanahoria",
        "nombre": "Pudrición blanda bacteriana",
        "nombre_cientifico": "Pectobacterium carotovorum",
        "tipo": Enfermedad.Tipo.BACTERIA,
        "gravedad": Enfermedad.Gravedad.MEDIA,
        "parte_afectada": Enfermedad.Parte.RAIZ,
        "perfil_visual": {"oscuro": 0.55, "amarillo": 0.30, "blanco": 0.20, "oxido": 0.60, "textura": 0.45},
        "descripcion": (
            "Zonas blandas, acuosas y de mal olor en la corona y el corazón de la raíz. "
            "Empieza por heridas o golpes y avanza rápido con calor y humedad."
        ),
        "como_afecta": (
            "Pudre la raíz en el campo y, sobre todo, en bolsas y almacén, donde contagia a las sanas."
        ),
        "como_combatir": (
            "• Preparar camas altas y bien drenadas; evitar el encharcamiento.\n"
            "• No golpear ni herir las raíces en la cosecha.\n"
            "• Lavar con agua limpia y escurrir bien antes de embolsar.\n"
            "• Descartar toda raíz blanda o con mal olor."
        ),
    },
    {
        "cultivo": "Zanahoria",
        "slug": "nematodo-nudo-zanahoria",
        "nombre": "Nematodo del nudo (agallas en la raíz)",
        "nombre_cientifico": "Meloidogyne spp.",
        "tipo": Enfermedad.Tipo.PLAGA,
        "gravedad": Enfermedad.Gravedad.MEDIA,
        "parte_afectada": Enfermedad.Parte.RAIZ,
        "perfil_visual": {"oscuro": 0.40, "amarillo": 0.20, "blanco": 0.10, "oxido": 0.75, "textura": 0.70},
        "descripcion": (
            "Gusanos microscópicos del suelo. Las plantas crecen desparejas y amarillentas; "
            "al arrancarlas, las raíces salen bifurcadas o con bolitas (agallas) en las raicillas."
        ),
        "como_afecta": "Deforma la raíz comestible y la deja sin valor comercial.",
        "como_combatir": (
            "• Rotar con maíz u otros cereales, que no multiplican este nematodo.\n"
            "• No sembrar zanahoria donde antes hubo agallas en raíces.\n"
            "• Mantener la parcela libre de malezas.\n"
            "• Consultar al agrónomo para un análisis de suelo."
        ),
    },
    {
        "cultivo": "Zanahoria",
        "slug": "oidio-cenicilla-zanahoria",
        "nombre": "Oídio o cenicilla de la zanahoria",
        "nombre_cientifico": "Erysiphe heraclei",
        "tipo": Enfermedad.Tipo.HONGO,
        "gravedad": Enfermedad.Gravedad.MEDIA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.05, "amarillo": 0.25, "blanco": 0.90, "oxido": 0.10, "textura": 0.45},
        "descripcion": (
            "Capa de polvo blanco ceniciento sobre hojas y pecíolos, más notoria en tiempo seco y templado. "
            "Las hojas afectadas pierden brillo, se tornan amarillas o violáceas y luego se secan."
        ),
        "como_afecta": (
            "Reduce el vigor del follaje en la etapa de engorde de la raíz, bajando el tamaño y dulzor de la "
            "zanahoria."
        ),
        "como_combatir": (
            "• Evitar estrés por falta de agua y exceso de nitrógeno.\n"
            "• Mantener buena densidad sin amontonar plantas tras el raleo.\n"
            "• Al observar las primeras manchas blancas en hojas viejas, consultar al agrónomo para control "
            "preventivo."
        ),
    },
    {
        "cultivo": "Zanahoria",
        "slug": "minador-hoja-zanahoria",
        "nombre": "Minador o pasador de la hoja",
        "nombre_cientifico": "Liriomyza spp.",
        "tipo": Enfermedad.Tipo.PLAGA,
        "gravedad": Enfermedad.Gravedad.MEDIA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.25, "amarillo": 0.45, "blanco": 0.45, "oxido": 0.15, "textura": 0.80},
        "descripcion": (
            "Galerías o túneles sinuosos de color blanquecino o pajizo dentro de las hojas, hechos por larvas "
            "amarillentas muy pequeñas. Las hojas muy minadas se secan desde las puntas."
        ),
        "como_afecta": (
            "Reduce el follaje fotosintético en pleno engorde de la raíz y facilita la entrada de hongos foliares."
        ),
        "como_combatir": (
            "• Colocar trampas amarillas adhesivas para capturar las moscas adultas.\n"
            "• Evitar insecticidas de amplio espectro al inicio para conservar avispitas benéficas parasitoides.\n"
            "• Retirar rastrojos después de la cosecha y consultar al agrónomo ante infestación alta."
        ),
    },
    {
        "cultivo": "Zanahoria",
        "slug": "gusano-cortador-zanahoria",
        "nombre": "Gusano cortador o tierrero",
        "nombre_cientifico": "Agrotis spp.",
        "tipo": Enfermedad.Tipo.PLAGA,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.TALLO,
        "perfil_visual": {"oscuro": 0.65, "amarillo": 0.20, "blanco": 0.05, "oxido": 0.45, "textura": 0.60},
        "descripcion": (
            "Orugas grises o marrón oscuro que se enrollan en círculo al tocarlas y viven enterradas junto al cuello "
            "de la planta. Salen de noche y cortan plántulas recién emergidas o roen la corona de la raíz."
        ),
        "como_afecta": (
            "Causa raleos irregulares y muerte de hileras completas de plántulas en germinación, obligando a "
            "resembrar."
        ),
        "como_combatir": (
            "• Preparar bien el suelo con antelación para exponer larvas al sol y eliminar malezas 2 semanas antes.\n"
            "• Aplicar riegos ligeros o cebos específicos al atardecer si se ven cortes frescos al amanecer.\n"
            "• Revisar bajo la tierra húmeda junto a las plántulas recién caídas antes de aplicar control."
        ),
    },
    # =========================================================================
    # PLAGAS CLAVE ADICIONALES EN MAÍZ, PAPA, TOMATE Y PIMENTÓN (VALLES CRUCEÑOS)
    # =========================================================================
    {
        "cultivo": "Maíz",
        "slug": "gusano-cogollero-maiz",
        "nombre": "Gusano cogollero del maíz",
        "nombre_cientifico": "Spodoptera frugiperda",
        "tipo": Enfermedad.Tipo.PLAGA,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.55, "amarillo": 0.45, "blanco": 0.15, "oxido": 0.30, "textura": 0.85},
        "descripcion": (
            "Plaga principal del maíz en los Valles Cruceños. Al inicio raspa las hojas dejando 'ventanas' "
            "transparentes; luego la larva verdosa o marrón con marca en 'Y' invertida en la cabeza se oculta "
            "dentro del cogollo devorando hojas nuevas y dejando abundante aserrín húmedo."
        ),
        "como_afecta": (
            "Destruye el punto de crecimiento en plantas jóvenes, retrasa la emisión de la espiga y puede bajar el "
            "rendimiento entre 30 % y 60 % si no se controla antes de que cierre el cogollo."
        ),
        "como_combatir": (
            "• Revisar 20 plantas por parcela cada 4 días desde la emergencia buscando raspaduras o excremento "
            "fresco.\n"
            "• Actuar cuando el 15–20 % de plantas tengan daño fresco en cogollo, aplicando temprano en la mañana "
            "directo al cogollo.\n"
            "• Usar control biológico (Bacillus thuringiensis, Trichogramma o extractos de neem) o insecticida "
            "recomendado rotando ingredientes activos.\n"
            "• Mantener el terreno libre de malezas gramíneas hospederas."
        ),
    },
    {
        "cultivo": "Maíz",
        "slug": "gusano-elotero-maiz",
        "nombre": "Gusano mazorquero o elotero",
        "nombre_cientifico": "Helicoverpa zea",
        "tipo": Enfermedad.Tipo.PLAGA,
        "gravedad": Enfermedad.Gravedad.MEDIA,
        "parte_afectada": Enfermedad.Parte.FRUTO,
        "perfil_visual": {"oscuro": 0.40, "amarillo": 0.65, "blanco": 0.15, "oxido": 0.40, "textura": 0.70},
        "descripcion": (
            "Larva robusta de tonos amarillo, verde o marrón con franjas laterales claras que ingresa por los "
            "cabellos "
            "(estigmas) de la mazorca y devora los granos lechosos de la punta dejando excremento granuloso."
        ),
        "como_afecta": (
            "Afecta directamente la venta de choclo fresco y abre la entrada a pudrición rosada por Fusarium en la "
            "punta."
        ),
        "como_combatir": (
            "• Usar variedades con chala larga y apretada que cubra bien la punta de la mazorca.\n"
            "• Vigilar cuando los cabellos estén recién emitidos; aplicar aceite mineral o Bacillus thuringiensis "
            "dirigido a los estigmas si hay postura.\n"
            "• Cosechar a tiempo y eliminar rastrojos tras el ciclo."
        ),
    },
    {
        "cultivo": "Papa",
        "slug": "gorgojo-andes-papa",
        "nombre": "Gorgojo de los Andes (Gusano blanco)",
        "nombre_cientifico": "Premnotrypes spp.",
        "tipo": Enfermedad.Tipo.PLAGA,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.RAIZ,
        "perfil_visual": {"oscuro": 0.55, "amarillo": 0.25, "blanco": 0.45, "oxido": 0.55, "textura": 0.75},
        "descripcion": (
            "Los adultos son escarabajos gris-marrones nocturnos que muerden bordes de hojas bajas en forma de media "
            "luna; "
            "el daño grave lo hacen las larvas blancas sin patas que perforan túneles tortuosos dentro del tubérculo."
        ),
        "como_afecta": (
            "Inutiliza la papa para mesa y semilla en Vallegrande y zonas altas de Comarapa, y facilita pudriciones "
            "en troje."
        ),
        "como_combatir": (
            "• Usar semilla completamente sana y realizar aporque alto y firme para impedir que bajen larvas.\n"
            "• Instalar zanjas o barreras plásticas en bordes de lotes nuevos cercanos a rastrojos viejos.\n"
            "• Aplicar hongos entomopatógenos (Beauveria) al aporque y no dejar papa olvidada ni descartes en el "
            "campo."
        ),
    },
    {
        "cultivo": "Papa",
        "slug": "polilla-papa",
        "nombre": "Polilla de la papa",
        "nombre_cientifico": "Phthorimaea operculella / Symmetrischema tangolias",
        "tipo": Enfermedad.Tipo.PLAGA,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.RAIZ,
        "perfil_visual": {"oscuro": 0.70, "amarillo": 0.20, "blanco": 0.15, "oxido": 0.45, "textura": 0.80},
        "descripcion": (
            "Polilla grisácea cuyas larvas blanquecinas o rosadas minan hojas y tallos en campo, y perforan galerías "
            "llenas de aserrín oscuro bajo la piel y ojos de los tubérculos tanto antes de cosechar como en almacén."
        ),
        "como_afecta": (
            "Destruye tubérculos guardados en semanas en épocas secas y cálidas, pudriendo semillas y sacos "
            "almacenados."
        ),
        "como_combatir": (
            "• Mantener el suelo húmedo y con aporque alto sin grietas para que la polilla no alcance los "
            "tubérculos.\n"
            "• No dejar papa cosechada expuesta en el campo durante la noche sin tapar.\n"
            "• Almacenar semilla tratada con baculovirus o polvo inerte/cal agrícola en ambiente ventilado y usar "
            "trampas de feromona."
        ),
    },
    {
        "cultivo": "Papa",
        "slug": "pulguilla-saltona-papa",
        "nombre": "Pulguilla saltona o pique",
        "nombre_cientifico": "Epitrix spp.",
        "tipo": Enfermedad.Tipo.PLAGA,
        "gravedad": Enfermedad.Gravedad.MEDIA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.50, "amarillo": 0.30, "blanco": 0.20, "oxido": 0.25, "textura": 0.90},
        "descripcion": (
            "Escarabajos diminutos negros brillantes que saltan al acercarse. Perforan cientos de pequeños huecos "
            "circulares en las hojas ('tiro de perdigón') que luego se secan alrededor."
        ),
        "como_afecta": (
            "En brotes recién emergidos frena el crecimiento de la planta; las larvas en suelo también raspan "
            "superficialmente la piel del tubérculo formando surquitos."
        ),
        "como_combatir": (
            "• Mantener buena humedad inicial del suelo y eliminar malezas solanáceas en los bordes.\n"
            "• Vigilar en los primeros 35 días tras la emergencia; si hay muchas hojas acribilladas, consultar al "
            "agrónomo."
        ),
    },
    {
        "cultivo": "Tomate",
        "slug": "polilla-tomate-tuta",
        "nombre": "Polilla o minador del tomate (Tuta)",
        "nombre_cientifico": "Tuta absoluta",
        "tipo": Enfermedad.Tipo.PLAGA,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.FRUTO,
        "perfil_visual": {"oscuro": 0.55, "amarillo": 0.35, "blanco": 0.25, "oxido": 0.30, "textura": 0.85},
        "descripcion": (
            "Plaga clave de Comarapa y Mairana. La larva verde-rosada excava galerías transparentes anchas en hojas "
            "(con excremento negro en el borde), perfora brotes apicales y hace agujeros con aserrín en frutos "
            "verdes y maduros."
        ),
        "como_afecta": (
            "Puede perder del 50 % al 100 % de los frutos comerciales si no se corta el ciclo reproductivo a tiempo."
        ),
        "como_combatir": (
            "• Instalar trampas con feromona sexual de Tuta absoluta (agua con jabón o delta) para detectar vuelos y "
            "capturar machos.\n"
            "• Deshojar y retirar fuera de la parcela en bolsa cerrada las hojas muy minadas y frutos perforados.\n"
            "• Rotar ingredientes activos junto con Bacillus thuringiensis para evitar resistencia en la zona."
        ),
    },
    {
        "cultivo": "Tomate",
        "slug": "mosca-blanca-tomate",
        "nombre": "Mosca blanca del tomate",
        "nombre_cientifico": "Bemisia tabaci / Trialeurodes vaporariorum",
        "tipo": Enfermedad.Tipo.PLAGA,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.25, "amarillo": 0.45, "blanco": 0.70, "oxido": 0.10, "textura": 0.55},
        "descripcion": (
            "Moscas blancas diminutas agrupadas bajo las hojas superiores; al sacudir la planta vuelan en nube. "
            "Cubren hojas con melaza brillante y negrilla, y causan maduración irregular o amarilla en frutos."
        ),
        "como_afecta": (
            "Su gravedad principal en los Valles Cruceños es transmitir virus que encrespan brotes y paralizan el "
            "cuajado."
        ),
        "como_combatir": (
            "• Proteger almácigos con malla fina antiáfidos y colocar trampas pegajosas amarillas desde el "
            "trasplante.\n"
            "• Eliminar inmediatamente plantas virosas tempranas y rastrojos viejos al terminar la cosecha.\n"
            "• Alternar jabón potásico/aceites con insecticidas sistémicos o biorracionales indicados por el agrónomo."
        ),
    },
    {
        "cultivo": "Tomate",
        "slug": "oidio-ceniza-tomate",
        "nombre": "Ceniza u oidiosis del tomate",
        "nombre_cientifico": "Leveillula taurica / Oidium neolycopersici",
        "tipo": Enfermedad.Tipo.HONGO,
        "gravedad": Enfermedad.Gravedad.MEDIA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.10, "amarillo": 0.50, "blanco": 0.85, "oxido": 0.10, "textura": 0.60},
        "descripcion": (
            "Manchas amarillas difusas en la cara superior de la hoja que se corresponden con un polvillo blanco "
            "harinoso "
            "en la cara inferior (envés) o en ambas caras. Las hojas terminan secándose."
        ),
        "como_afecta": (
            "Muy frecuente en invernaderos y parcelas secas con rocío matutino en Mairana y Comarapa; defolia "
            "prematuramente y reduce calibre."
        ),
        "como_combatir": (
            "• Evitar exceso de nitrógeno y mantener buena ventilación mediante desbrote y deshoje inferior.\n"
            "• Aplicar azufre micronizado en horas frescas o fungicidas específicos recomendados por el agrónomo."
        ),
    },
    {
        "cultivo": "Pimentón",
        "slug": "pulgones-pimenton",
        "nombre": "Pulgones o áfidos del pimentón",
        "nombre_cientifico": "Myzus persicae / Aphis gossypii",
        "tipo": Enfermedad.Tipo.PLAGA,
        "gravedad": Enfermedad.Gravedad.ALTA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.25, "amarillo": 0.45, "blanco": 0.25, "oxido": 0.15, "textura": 0.65},
        "descripcion": (
            "Colonias apretadas de insectos blandos verdes o oscuros bajo los brotes tiernos, botones florales y "
            "envés de hojas, "
            "acompañados de hojas abarquilladas hacia abajo, pieles blancas mudadas y melaza pegajosa."
        ),
        "como_afecta": (
            "Deforma brotes y flores y es el principal vector de virus (CMV, PVY) que arruinan lotes enteros de "
            "pimentón."
        ),
        "como_combatir": (
            "• Revisar semanalmente los cogollos y usar trampas amarillas alrededor de almácigos y surcos.\n"
            "• Conservar enemigos naturales (mariquitas, crisopas) aplicando jabón potásico antes de usar químicos "
            "fuertes."
        ),
    },
    {
        "cultivo": "Pimentón",
        "slug": "aranita-roja-pimenton",
        "nombre": "Arañuela roja o ácaro",
        "nombre_cientifico": "Tetranychus urticae",
        "tipo": Enfermedad.Tipo.PLAGA,
        "gravedad": Enfermedad.Gravedad.MEDIA,
        "parte_afectada": Enfermedad.Parte.HOJA,
        "perfil_visual": {"oscuro": 0.20, "amarillo": 0.55, "blanco": 0.30, "oxido": 0.45, "textura": 0.70},
        "descripcion": (
            "Punteado amarillento o plateado fino en el haz de las hojas, que se abarquillan hacia abajo y adquieren "
            "aspecto tostado o bronceado. Con lupa en el envés se ven ácaros diminutos rojizos y telarañas finas."
        ),
        "como_afecta": (
            "Se dispara en épocas secas y calurosas en Mairana y Saipina, deteniendo la floración y causando caída "
            "de hojas."
        ),
        "como_combatir": (
            "• Evitar el estrés hídrico y el polvo en caminos cercanos al cultivo.\n"
            "• Revisar los focos iniciales en bordes; consultar al agrónomo para acaricidas específicos o azufre "
            "mojable en rotación."
        ),
    },
]


class Command(BaseCommand):
    help = "Carga enfermedades y plagas reales de referencia para los Valles Cruceños (idempotente)."

    @transaction.atomic
    def handle(self, *args, **opts):
        eliminadas, _ = Enfermedad.objects.filter(slug__in=OBSOLETAS).delete()
        cultivos = {c.nombre: c for c in Cultivo.objects.all()}
        creadas, actualizadas = 0, 0
        for datos in ENFERMEDADES:
            cultivo = cultivos.get(datos["cultivo"])
            if not cultivo:
                self.stdout.write(
                    self.style.WARNING(f"  Omitida {datos['nombre']}: no existe cultivo {datos['cultivo']}")
                )
                continue
            campos = {
                "slug": datos["slug"],
                "nombre_cientifico": datos["nombre_cientifico"],
                "tipo": datos["tipo"],
                "gravedad": datos["gravedad"],
                "parte_afectada": datos["parte_afectada"],
                "perfil_visual": datos["perfil_visual"],
                "descripcion": datos["descripcion"],
                "como_afecta": datos["como_afecta"],
                "como_combatir": datos["como_combatir"],
                "activa": True,
            }
            obj, creado = Enfermedad.objects.get_or_create(
                cultivo=cultivo,
                nombre=datos["nombre"],
                defaults=campos,
            )
            if creado:
                creadas += 1
            else:
                obj.slug = (
                    datos["slug"]
                    if not Enfermedad.objects.exclude(pk=obj.pk).filter(slug=datos["slug"]).exists()
                    else obj.slug
                )
                obj.nombre_cientifico = datos["nombre_cientifico"]
                obj.tipo = datos["tipo"]
                obj.gravedad = datos["gravedad"]
                obj.parte_afectada = datos["parte_afectada"]
                obj.perfil_visual = datos["perfil_visual"]
                obj.descripcion = datos["descripcion"]
                obj.como_afecta = datos["como_afecta"]
                obj.como_combatir = datos["como_combatir"]
                obj.save()
                actualizadas += 1
        self.stdout.write(
            self.style.SUCCESS(
                f"Enfermedades cargadas: {creadas} nuevas, {actualizadas} actualizadas, {eliminadas} retiradas "
                f"(total: {Enfermedad.objects.count()})."
            )
        )
