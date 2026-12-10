"""Contenido técnico de los 6 cultivos principales de AgroValle.

Lo aplica el comando ``actualizar_cultivos``. Cada actividad trae:
  - pasos: cómo hacerla, un paso por línea (el productor los ve numerados);
  - reco: la recomendación principal;
  - datos: datos clave, uno por línea.

Las cifras salen de manuales técnicos de institutos agrícolas y universidades:
  - INIA Perú: Buenas prácticas agrícolas en el cultivo de papa; manejo de maíz amiláceo,
    amarillo duro y morado (distanciamiento 0,80 × 0,50 m, nitrógeno fraccionado 50/50).
  - FAO: Guía de campo de los cultivos andinos.
  - IBTA-PROINPA (Bolivia): nitrógeno de la papa mitad a la siembra y mitad al primer aporque.
  - INTA Argentina (San Juan, Anguil, Neuquén) e INIA Chile: siembra, raleo y semilla de zanahoria.
  - Gobierno de Argentina (Santiago del Estero) y UNLP: manejo y cosecha de pimiento.
  - SENASA Perú (guía BPA tomate) y UNLP: tutorado, desbrote y trampas de Tuta absoluta.
  - Univ. de Puerto Rico, guía técnica de pepino (Nicaragua): siembra y cosecha de pepino.
Las dosis de fertilizante quedan "según análisis de suelo": dependen de cada parcela.
"""

SEGUN_ANALISIS = "Según análisis de suelo e indicación del agrónomo"

CONTENIDO = {
    # ------------------------------------------------------------------ PAPA
    "Papa": {
        "nombre_cientifico": "Solanum tuberosum L.",
        "descripcion": (
            "Tubérculo principal de los valles. Ciclo de 4 a 5 meses según la variedad. "
            "Prefiere clima fresco (15 a 20 °C) y suelos sueltos, profundos y con buen drenaje."
        ),
        "etapas": {
            1: "Preparar el terreno, elegir semilla sana y sembrar con el abono de fondo.",
            2: "Los brotes salen entre 20 y 30 días después de la siembra. Se cuentan las fallas.",
            3: "Deshierbe y aporques: protegen a los tubérculos del sol, la polilla y el gorgojo.",
            4: "El agua es clave desde el inicio de la tuberización hasta el llenado. "
               "El nitrógeno se divide entre la siembra y el primer aporque.",
            5: "Revisar seguido para detectar a tiempo gorgojo, polilla y tizón tardío.",
            6: "Cortar el follaje antes de cosechar para que la piel se endurezca.",
            7: "Guardar la papa sana, seca y seleccionada para venta o semilla.",
        },
        "actividades": {
            "Preparación del suelo (arado y rastra)": (
                "Arar a 25–30 cm de profundidad con suelo en su punto (ni seco ni barroso).\n"
                "Pasar la rastra hasta deshacer los terrones grandes.\n"
                "Incorporar el abono orgánico bien descompuesto.\n"
                "Retirar piedras y restos de la cosecha anterior.",
                "Incorpore materia orgánica bien descompuesta; el estiércol fresco trae plagas y enfermedades.",
                "Profundidad de arado: 25 a 30 cm\n"
                "No repetir papa en el mismo terreno antes de 3 años (rotar con maíz, haba o cereales)",
            ),
            "Selección y desinfección de la semilla": (
                "Escoger tubérculos sanos, sin cortes, golpes ni pudriciones.\n"
                "Separar los de 40 a 60 g (tamaño de un huevo).\n"
                "Usar semilla con brotes cortos, gruesos y fuertes.\n"
                "Desinfectar solo si el agrónomo lo indica.",
                "Use semilla sana, de 40 a 60 g, con brotes cortos y fuertes. "
                "La semilla mala es el origen de muchas enfermedades.",
                "Peso ideal de la semilla: 40 a 60 g\n"
                "Brotes de 1 a 2 cm: ni muy largos ni débiles\n"
                "A 0,80 × 0,30 m se necesitan unas 41.000 semillas por hectárea",
                {"dosis": "1.700 a 2.500 kg de semilla por hectárea (según el tamaño del tubérculo)"},
            ),
            "Siembra con fertilización de fondo": (
                "Abrir los surcos a 0,80 m uno de otro.\n"
                "Echar el abono y el fertilizante al fondo del surco y taparlo con una capa delgada de tierra.\n"
                "Colocar la semilla cada 30 cm, con los brotes hacia arriba.\n"
                "Tapar con 10 cm de tierra.",
                "Coloque el fertilizante al fondo del surco, sin contacto directo con la semilla.",
                "Entre surcos: 0,80 m\n"
                "Entre plantas: 0,30 m\n"
                "Al sembrar va la mitad del nitrógeno y todo el fósforo y potasio",
            ),
            "Riego de establecimiento (si no llueve)": (
                "Regar solo si el suelo está seco.\n"
                "Dar un riego ligero que humedezca el surco.\n"
                "No dejar agua estancada.",
                "Riego ligero; el encharcamiento pudre la semilla.",
                "El suelo debe estar húmedo, no mojado\n"
                "El exceso de agua al inicio pudre la semilla",
            ),
            "Revisar emergencia y fallas": (
                "Recorrer los surcos cuando haya brotado la mayoría.\n"
                "Contar los golpes sin planta en 10 metros de surco.\n"
                "Escarbar una falla para ver si la semilla se pudrió o la comió alguna plaga.\n"
                "Anotar el porcentaje de plantas que nacieron.",
                "Anote el porcentaje de plantas que nacieron y saque foto si encuentra semillas podridas.",
                "Los brotes salen entre 20 y 30 días después de sembrar\n"
                "Más de 10 % de fallas: avisar al agrónomo",
            ),
            "Deshierbe": (
                "Sacar las malezas con azadón o a mano, con el suelo húmedo.\n"
                "Cuidar de no cortar los tallos ni los estolones.\n"
                "Sacar las malezas fuera de la parcela.",
                "Deshierbe con suelo húmedo y antes de que las malezas den semilla.",
                "El primer mes y medio es cuando las malezas más dañan a la papa\n"
                "Muchas malezas (como la hierba mora) son hospederas de plagas de la papa",
            ),
            "Primer aporque": (
                "Esperar a que las plantas midan 15 a 20 cm.\n"
                "Arrimar tierra húmeda a la base de los tallos formando un camellón.\n"
                "Aprovechar para aplicar la segunda parte del nitrógeno antes de cubrir.",
                "Aporque con suelo húmedo, cubriendo bien la base de los tallos.",
                "Altura de la planta: 15 a 20 cm\n"
                "Junto con el aporque va la otra mitad del nitrógeno",
            ),
            "Segundo aporque": (
                "Volver a arrimar tierra unos 20 días después del primer aporque.\n"
                "Dejar el camellón alto, firme y sin grietas.\n"
                "Revisar que ningún tubérculo quede a la vista.",
                "Un camellón alto evita que los tubérculos se pongan verdes y que entren la polilla y el gorgojo.",
                "Se hace 15 a 20 días después del primer aporque\n"
                "Tubérculo al sol = papa verde, que no se vende",
            ),
            "Fertilización complementaria (con el aporque)": (
                "Pesar la cantidad indicada por el agrónomo.\n"
                "Aplicarla al costado de las plantas, sin tocar los tallos.\n"
                "Taparla enseguida con la tierra del aporque.",
                "Aplique con suelo húmedo y tápelo para que no se pierda el nitrógeno.",
                "Es la otra mitad del nitrógeno; la primera fue a la siembra\n"
                "Nitrógeno muy tarde = mucha hoja y poca papa",
            ),
            "Riego en floración y llenado": (
                "Revisar la humedad del suelo a 15 cm de profundidad.\n"
                "Regar por surco sin que el agua suba por encima del camellón.\n"
                "Mantener la humedad pareja hasta que las hojas empiecen a amarillar.",
                "Es la etapa en que la papa más necesita agua.",
                "La falta de agua en el inicio de la tuberización baja mucho el rendimiento\n"
                "Riego desparejo: tubérculos deformes o partidos",
            ),
            "Monitoreo de plagas (gorgojo de los Andes, polilla)": (
                "Revisar 10 plantas al azar en distintas partes de la parcela.\n"
                "Buscar hojas mordidas en media luna (gorgojo) y hojas o tallos minados (polilla).\n"
                "Escarbar al pie de 2 o 3 plantas y revisar los tubérculos.\n"
                "Anotar lo que vio y avisar si hay daño.",
                "Revise 10 plantas al azar y anote lo que ve. Consulte con foto si hay daño.",
                "El gorgojo adulto camina de noche; su daño se ve de día en los bordes de las hojas\n"
                "Las trampas con feromona ayudan a ver si hay polilla",
            ),
            "Monitoreo de tizón tardío": (
                "Revisar las hojas de abajo, sobre todo después de días nublados y lluviosos.\n"
                "Buscar manchas oscuras que crecen rápido y un moho blanco por debajo de la hoja.\n"
                "Si las encuentra, sacar foto y consultar ese mismo día.",
                "Más riesgo con días nublados, lluvia y neblina. Ante manchas oscuras en hojas, consulte enseguida.",
                "El tizón avanza con 12 a 20 °C y mucha humedad\n"
                "Puede secar todo el follaje en menos de una semana",
            ),
            "Corte del follaje": (
                "Cortar o aplastar los tallos al ras del camellón.\n"
                "Retirar el follaje si tenía tizón.\n"
                "Esperar 2 a 3 semanas antes de cosechar.",
                "Ayuda a que la piel del tubérculo se endurezca y no se pele al cosechar.",
                "Cosechar 2 a 3 semanas después del corte\n"
                "La piel firme aguanta mejor el transporte y el almacén",
            ),
            "Cosecha": (
                "Cosechar con suelo seco, en horas frescas.\n"
                "Sacar los tubérculos sin golpearlos ni cortarlos.\n"
                "Juntarlos a la sombra y separar los dañados.\n"
                "No dejar papa cosechada en el campo de noche (polilla).",
                "Coseche con suelo seco y no deje los tubérculos al sol.",
                "Papa al sol: se pone verde y amarga\n"
                "Los golpes abren la puerta a pudriciones en el almacén",
            ),
            "Selección y clasificación por tamaño": (
                "Separar la papa en grupos: grande y mediana para venta, de 40 a 60 g para semilla.\n"
                "Apartar las verdes, cortadas, agusanadas o podridas.\n"
                "Trabajar a la sombra y llenar los sacos sin golpear la papa.",
                "Clasifique a la sombra: el sol pone verde la papa en pocas horas.",
                "Semilla: tubérculos sanos de 40 a 60 g\n"
                "Papa pareja en tamaño = mejor precio",
            ),
            "Almacenamiento": (
                "Seleccionar: venta, semilla y descarte.\n"
                "Guardar la papa de consumo en un lugar fresco, oscuro y ventilado.\n"
                "Guardar la semilla con luz difusa (sin sol directo) para que dé brotes fuertes.\n"
                "Revisar cada semana y sacar las que se pudran.",
                "Lugar fresco, oscuro y ventilado para consumo; luz difusa para semilla.",
                "Papa de consumo en oscuridad: no se pone verde\n"
                "Semilla en luz difusa: brotes cortos y fuertes\n"
                "Nunca guardar papa mojada o golpeada",
            ),
        },
    },
    # ------------------------------------------------------------------ MAÍZ
    "Maíz": {
        "nombre_cientifico": "Zea mays L.",
        "descripcion": (
            "Para grano o choclo. Ciclo de unos 5 meses para grano seco y de 3,5 a 4 meses para choclo. "
            "Necesita sol pleno y agua segura en la floración."
        ),
        "etapas": {
            1: "Preparar el terreno y sembrar con el abono de fondo.",
            2: "Las plantas salen entre 7 y 12 días. Se resiembran las fallas a tiempo.",
            3: "Raleo, deshierbe y aporque en el primer mes y medio.",
            4: "El nitrógeno se divide entre la siembra y el aporque. La floración no puede pasar sed.",
            5: "El gusano cogollero es la plaga principal: hay que vigilarlo desde que nacen las plantas.",
            6: "Choclo con grano lechoso o grano seco y duro, según el destino.",
            7: "Secar bien el grano y guardarlo protegido del gorgojo y la humedad.",
        },
        "actividades": {
            "Preparación del suelo": (
                "Arar y rastrear hasta dejar el suelo suelto.\n"
                "Incorporar abono orgánico descompuesto.\n"
                "Surcar a 0,80 m.",
                "Prepare el suelo con anticipación para que las malezas nazcan y se eliminen antes de sembrar.",
                "Distancia entre surcos: 0,80 m\n"
                "Rotar con papa, haba o arveja ayuda al suelo",
            ),
            "Siembra con fertilización de fondo": (
                "Aplicar el fertilizante al fondo del surco y taparlo con un poco de tierra.\n"
                "Sembrar golpes cada 0,50 m.\n"
                "Poner 2 a 3 semillas por golpe a unos 5 cm de profundidad.\n"
                "Tapar y apisonar suave.",
                "2 a 3 semillas por golpe. Al sembrar va todo el fósforo y potasio y la mitad del nitrógeno.",
                "0,80 m entre surcos y 0,50 m entre golpes\n"
                "Con 2 plantas por golpe: unas 50.000 plantas por hectárea\n"
                "Profundidad de siembra: unos 5 cm",
            ),
            "Revisar emergencia y resembrar fallas": (
                "Contar los golpes sin plantas en varios surcos.\n"
                "Resembrar las fallas lo antes posible.\n"
                "Anotar el porcentaje de plantas nacidas.",
                "Resiembre rápido: una planta que nace tarde queda chica y da mazorca pequeña.",
                "Las plantas salen entre 7 y 12 días\n"
                "Resembrar antes de los 10 días de la emergencia",
            ),
            "Raleo": (
                "Esperar a que las plantas tengan 3 o 4 hojas.\n"
                "Dejar 2 plantas por golpe, las más vigorosas.\n"
                "Cortar las que sobran al ras del suelo para no dañar las raíces de las que quedan.",
                "Deje las plantas más vigorosas.",
                "Dejar 2 plantas por golpe\n"
                "Demasiadas plantas = mazorcas pequeñas",
            ),
            "Deshierbe": (
                "Sacar las malezas con azadón cuando todavía son pequeñas.\n"
                "No cortar las raíces del maíz.\n"
                "Retirar las malezas de la parcela.",
                "Mantenga limpio el cultivo durante el primer mes y medio.",
                "Las malezas compiten más en los primeros 30 a 45 días\n"
                "Malezas grandes también esconden al cogollero",
            ),
            "Aporque": (
                "Hacerlo cuando las plantas tengan de 6 a 8 hojas.\n"
                "Aplicar antes el nitrógeno al costado de las plantas.\n"
                "Arrimar tierra a la base para tapar el fertilizante y afirmar la planta.",
                "El aporque afirma la planta contra el viento y tapa el fertilizante.",
                "Plantas con 6 a 8 hojas\n"
                "Va junto con la segunda mitad del nitrógeno",
            ),
            "Fertilización nitrogenada (con el aporque)": (
                "Pesar la cantidad indicada por el agrónomo.\n"
                "Aplicarla a 5–10 cm del tallo, con suelo húmedo.\n"
                "Taparla enseguida con el aporque.",
                "Aplique con suelo húmedo y tape la urea: al aire libre se pierde.",
                "Es la segunda mitad del nitrógeno (50 % a la siembra y 50 % al aporque)\n"
                "Hojas de abajo amarillas en forma de V: falta nitrógeno",
            ),
            "Riego en floración (si no llueve)": (
                "Vigilar la humedad del suelo desde que asoma la panoja.\n"
                "Regar si el suelo está seco a 15 cm de profundidad.\n"
                "Mantener la humedad hasta que los cabellos se sequen.",
                "La falta de agua en floración baja mucho el rendimiento.",
                "Etapa crítica: desde una semana antes hasta dos semanas después de la floración\n"
                "Sin agua en floración, la mazorca queda con huecos (granos sin formar)",
            ),
            "Monitoreo de gusano cogollero": (
                "Revisar 20 plantas seguidas en varios puntos de la parcela.\n"
                "Buscar hojas raspadas, agujeros y aserrín en el cogollo.\n"
                "Contar cuántas de las 20 tienen daño fresco.\n"
                "Si son 3 o más, avisar al agrónomo.",
                "Revise el cogollo de 20 plantas; consulte si hay daño.",
                "Actuar cuando el 15–20 % de las plantas tenga daño fresco\n"
                "Revisar cada 4 a 7 días durante el primer mes y medio\n"
                "El control funciona mejor cuando el gusano es pequeño",
            ),
            "Monitoreo de plagas y enfermedades": (
                "Revisar hojas, tallos y mazorcas en 20 plantas.\n"
                "Buscar polvo color óxido (roya), manchas largas (tizón) y gusanos en la punta de la mazorca.\n"
                "Sacar foto de lo que encuentre y consultar.",
                "Vigile sobre todo la hoja de la mazorca: es la que más llena el grano.",
                "Tizón y roya avanzan con tiempo fresco y húmedo\n"
                "El gusano mazorquero entra por los cabellos",
            ),
            "Cosecha de choclo (si es para choclo)": (
                "Revisar que los cabellos estén secos y de color café.\n"
                "Apretar un grano con la uña: debe salir un jugo lechoso.\n"
                "Cosechar en horas frescas y llevar rápido a la venta.",
                "Coseche en la mañana y venda pronto: el choclo pierde dulzura en pocas horas.",
                "Punto de choclo: unos 20 días después de que salen los cabellos\n"
                "Grano lechoso = choclo; grano pastoso = ya pasó",
            ),
            "Cosecha de grano": (
                "Revisar que la chala esté seca y el grano duro.\n"
                "Quitar algunos granos: deben tener una capa negra en la base.\n"
                "Cosechar las mazorcas con tiempo seco.",
                "Coseche cuando la chala esté seca y el grano duro.",
                "La capa negra en la base del grano indica madurez\n"
                "No dejar las mazorcas en el campo con lluvias: se pudren",
            ),
            "Secado y desgrane": (
                "Secar las mazorcas al sol sobre lonas o tarimas, sin contacto con el suelo.\n"
                "Voltearlas cada día.\n"
                "Desgranar cuando el grano suene duro y se quiebre al morderlo.\n"
                "Limpiar el grano de basura y granos podridos.",
                "Seque bien antes de guardar: el grano húmedo se pudre y se llena de hongos.",
                "Guardar con 13 a 14 % de humedad\n"
                "Grano podrido o con moho rosado: descartar, puede tener toxinas",
            ),
            "Almacenamiento": (
                "Guardar en bolsas o silos limpios y secos.\n"
                "Poner las bolsas sobre tarimas, separadas de la pared.\n"
                "Revisar cada 15 días si hay gorgojo o humedad.",
                "Proteja el grano del gorgojo y la humedad.",
                "Bolsas sobre tarimas, nunca en el piso\n"
                "Polvillo y granos con agujeros = gorgojo",
            ),
        },
    },
    # ---------------------------------------------------------------- PEPINO
    "Pepino": {
        "nombre_cientifico": "Cucumis sativus L.",
        "descripcion": (
            "Ciclo corto: la cosecha empieza a los 45 a 55 días de la siembra. "
            "Le gusta el calor (óptimo cerca de 25 °C), necesita riego frecuente y tutorado."
        ),
        "etapas": {
            1: "Preparar camas sueltas y bien drenadas y sembrar con el abono de fondo.",
            2: "Con suelo tibio, las plantas salen en 5 a 7 días.",
            3: "Raleo, deshierbe y tutorado en espaldera.",
            4: "El pepino es muy sensible a la falta de agua; regar seguido sin mojar las hojas.",
            5: "Oídio y mildiu son las enfermedades principales; la mosca blanca y los trips, las plagas.",
            6: "Se cosecha varias veces por semana, con el fruto verde y firme.",
            7: "Seleccionar por tamaño y forma para la venta.",
        },
        "actividades": {
            "Preparación del suelo y camas": (
                "Arar y rastrear hasta dejar el suelo suelto.\n"
                "Incorporar abono orgánico bien descompuesto.\n"
                "Formar camas o surcos altos para que el agua no se estanque.",
                "El pepino no tolera el encharcamiento: haga camas altas.",
                "Entre surcos: 1,2 a 1,5 m\n"
                "Suelo bien drenado y con materia orgánica",
            ),
            "Siembra con fertilización de fondo": (
                "Aplicar el abono y el fertilizante de fondo y mezclarlos con la tierra.\n"
                "Sembrar golpes cada 30 a 40 cm.\n"
                "Poner 2 a 3 semillas por golpe a 1–2 cm de profundidad.\n"
                "Regar después de sembrar.",
                "Siembre con el suelo húmedo y tibio; con frío las semillas tardan y se pudren.",
                "2 a 3 semillas por golpe\n"
                "Profundidad: 1 a 2 cm\n"
                "Temperatura ideal para crecer: 18 a 30 °C",
            ),
            "Revisar emergencia": (
                "Contar los golpes sin plantas.\n"
                "Resembrar las fallas enseguida.\n"
                "Anotar el porcentaje de plantas nacidas.",
                "Resiembre pronto para que toda la parcela produzca pareja.",
                "Las plantas salen en 5 a 7 días con suelo tibio",
            ),
            "Raleo": (
                "Esperar a que las plantas tengan 2 o 3 hojas verdaderas.\n"
                "Dejar 1 o 2 plantas por golpe, las más fuertes.\n"
                "Cortar las demás con tijera, sin arrancarlas.",
                "Corte con tijera: arrancar daña las raíces de las que quedan.",
                "Dejar 1 a 2 plantas por golpe",
            ),
            "Deshierbe": (
                "Sacar las malezas a mano cerca de las plantas.\n"
                "Usar azadón solo entre surcos, superficial.\n"
                "Retirar las malezas de la parcela.",
                "Las raíces del pepino son superficiales: deshierbe con cuidado.",
                "Las malezas hospedan mosca blanca, trips y pulgones",
            ),
            "Tutorado (espalderas)": (
                "Clavar estacas cada 2 a 3 m a lo largo del surco.\n"
                "Tender alambre o pita arriba (a unos 1,8 m) y al medio, o colgar malla.\n"
                "Guiar las guías hacia arriba y amarrarlas sin apretar.",
                "Guiar las guías hacia arriba mejora la calidad del fruto.",
                "Altura de la espaldera: unos 1,8 m\n"
                "Frutos colgando: más rectos, limpios y sanos",
            ),
            "Riego frecuente": (
                "Regar seguido, por surco o goteo, al pie de las plantas.\n"
                "Regar temprano por la mañana.\n"
                "No dejar que el suelo se seque, sobre todo en floración y cosecha.",
                "Riego regular; evite mojar las hojas.",
                "El pepino es muy sensible a la falta de agua\n"
                "Falta de agua: frutos amargos, torcidos o con punta delgada\n"
                "El goteo ahorra agua y reduce enfermedades",
            ),
            "Fertilización complementaria": (
                "Aplicar el fertilizante al costado de las plantas.\n"
                "Taparlo con un poco de tierra.\n"
                "Regar enseguida.",
                "No se exceda con el nitrógeno: brotes muy tiernos atraen oídio y pulgones.",
                "Aplicar al inicio de la floración\n"
                "Dosis según análisis de suelo",
            ),
            "Monitoreo de oídio y mildiu": (
                "Revisar las hojas viejas por arriba y por abajo.\n"
                "Polvo blanco = oídio; manchas amarillas en cuadros = mildiu.\n"
                "Sacar foto y consultar al ver las primeras manchas.",
                "Polvo blanco o manchas amarillas en hojas: consulte.",
                "El mildiu avanza con humedad y rocío; el oídio, con tiempo seco\n"
                "Actuar con las primeras manchas, no cuando ya está toda la hoja",
            ),
            "Inicio de cosecha": (
                "Cortar los frutos verdes y firmes con tijera o cuchillo, dejando un pedazo de pedúnculo.\n"
                "No jalar las guías.\n"
                "Cosechar en horas frescas.",
                "Coseche cada 2 a 3 días: el fruto que se pasa se pone amarillo y la planta produce menos.",
                "Primera cosecha: 45 a 55 días después de sembrar\n"
                "Tamaño de venta: 17 a 20 cm, color verde oscuro\n"
                "Fruto amarillo = muy maduro, sabor fuerte",
            ),
            "Fin de cosecha": (
                "Hacer la última pasada de cosecha.\n"
                "Arrancar y sacar los restos del cultivo.\n"
                "Recoger estacas y alambre para el próximo ciclo.",
                "Saque los restos del cultivo: guardan enfermedades y plagas para la próxima siembra.",
                "No repetir pepino, zapallo ni sandía en la misma parcela al siguiente ciclo",
            ),
            "Selección y clasificación": (
                "Separar por tamaño y forma.\n"
                "Descartar frutos torcidos, golpeados o amarillos.\n"
                "Guardar a la sombra en cajas limpias.",
                "Mantenga los pepinos a la sombra: con el sol se arrugan y pierden peso.",
                "Fruto recto, verde y firme = mejor precio",
            ),
        },
    },
    # ------------------------------------------------------------- ZANAHORIA
    "Zanahoria": {
        "nombre_cientifico": "Daucus carota L.",
        "descripcion": (
            "Raíz que necesita suelo suelto, profundo y sin piedras. Ciclo de 3 a 4 meses. "
            "Germina mejor con 20 a 30 °C y suelo siempre húmedo."
        ),
        "etapas": {
            1: "Mullir bien el suelo y sembrar a chorrillo, poco profundo.",
            2: "Las plantas salen entre 10 y 15 días; el suelo no debe secarse.",
            3: "Dos raleos, deshierbe y aporque ligero.",
            4: "Riego regular y parejo para que la raíz no se raje.",
            5: "Vigilar quema de hojas, gusano cortador y minador.",
            6: "Cosechar con la raíz de tamaño comercial y el suelo húmedo.",
            7: "Lavar, seleccionar y clasificar.",
        },
        "actividades": {
            "Preparación del suelo (bien mullido)": (
                "Arar a 25–30 cm de profundidad.\n"
                "Pasar la rastra hasta que no queden terrones.\n"
                "Retirar piedras y raíces.\n"
                "Formar camellones o camas.",
                "Sin terrones ni piedras para que la raíz crezca recta.",
                "Profundidad de suelo suelto: 25 a 30 cm\n"
                "Terrones y piedras = zanahorias bifurcadas",
            ),
            "Siembra con fertilización de fondo": (
                "Mezclar el abono descompuesto y el fertilizante con la tierra de la cama.\n"
                "Abrir líneas poco profundas, a 20–40 cm una de otra.\n"
                "Echar la semilla a chorrillo y tapar con una capa fina de tierra.\n"
                "Regar con lluvia fina.",
                "No use estiércol fresco: deforma las raíces.",
                "Profundidad: no más de 1 cm\n"
                "Semilla: 2,5 a 4 kg por hectárea\n"
                "Germina mejor con 20 a 30 °C",
            ),
            "Riego de establecimiento": (
                "Regar seguido y con poca agua hasta que nazcan las plantas.\n"
                "Evitar que se forme costra en la superficie.",
                "Mantenga el suelo húmedo hasta que nazca: si se seca, la semilla no brota.",
                "La semilla es pequeña y está muy cerca de la superficie\n"
                "Costra dura = plantas que no pueden salir",
            ),
            "Revisar emergencia": (
                "Revisar las líneas de siembra.\n"
                "Ver si hay tramos sin plantas.\n"
                "Anotar cómo fue la emergencia.",
                "Si hay tramos largos sin plantas, consulte antes de resembrar.",
                "Las plantas salen entre 10 y 15 días",
            ),
            "Primer raleo": (
                "Esperar a que las plantas tengan 3 o 4 hojas verdaderas.\n"
                "Sacar las plantas más débiles, dejando una cada 2 a 3 cm.\n"
                "Regar después para afirmar las que quedan.",
                "Ralee con el suelo húmedo para no mover las plantas que quedan.",
                "Hacerlo con plantas de 3 a 4 hojas (unos 20 días)\n"
                "Sin raleo las raíces salen delgadas y torcidas",
            ),
            "Deshierbe": (
                "Sacar las malezas a mano dentro de las líneas.\n"
                "Usar azadón solo entre líneas.\n"
                "Hacerlo antes de que las malezas tapen a la zanahoria.",
                "La zanahoria crece lento al inicio y pierde fácilmente contra las malezas.",
                "El primer mes es el más delicado\n"
                "Deshierbar con suelo húmedo",
            ),
            "Segundo raleo": (
                "Dejar una planta cada 4 a 5 cm.\n"
                "Las zanahorias que se sacan ya pueden venderse como baby.\n"
                "Regar después del raleo.",
                "El segundo raleo define el tamaño final de la raíz.",
                "Distancia final: una planta cada 5 cm\n"
                "Se hace unos 15 días después del primer raleo",
            ),
            "Aporque ligero": (
                "Arrimar un poco de tierra a las plantas.\n"
                "Cubrir la parte de arriba de la raíz (los hombros).",
                "Cubrir los hombros de la raíz para que no se pongan verdes.",
                "Hombros al sol = zanahoria verde y amarga",
            ),
            "Fertilización complementaria": (
                "Aplicar el fertilizante al costado de las líneas.\n"
                "Taparlo con un poco de tierra.\n"
                "Regar enseguida.",
                "No se exceda con el nitrógeno: da mucha hoja y raíces con pelos.",
                "Nunca estiércol fresco cerca de la siembra\n"
                "Dosis según análisis de suelo",
            ),
            "Monitoreo de plagas y enfermedades": (
                "Revisar las hojas viejas buscando manchas negras (quema de hoja).\n"
                "Buscar plantas cortadas al pie (gusano cortador) y galerías en las hojas (minador).\n"
                "Sacar foto y consultar si encuentra daño.",
                "Revise la parcela cada semana, sobre todo en tiempo húmedo.",
                "La quema de hoja (Alternaria) avanza con humedad\n"
                "Si se pierde la hoja, la raíz deja de engrosar",
            ),
            "Cosecha": (
                "Regar uno o dos días antes si el suelo está duro.\n"
                "Aflojar la tierra con una horqueta a un lado de la línea.\n"
                "Sacar las zanahorias tirando del follaje sin quebrarlas.\n"
                "Ponerlas a la sombra enseguida.",
                "Coseche con suelo húmedo y suelto para que no se quiebren.",
                "Cosecha: 90 a 120 días después de sembrar, según la variedad\n"
                "Si se pasa de tiempo, la raíz se raja y se pone leñosa",
            ),
            "Lavado, selección y clasificación": (
                "Lavar con agua limpia.\n"
                "Separar por tamaño.\n"
                "Descartar las rajadas, bifurcadas, verdes o golpeadas.\n"
                "Escurrir bien antes de embolsar.",
                "Use agua limpia y escurra bien: la zanahoria húmeda se pudre en la bolsa.",
                "Raíz recta, lisa y de color parejo = mejor precio",
            ),
        },
    },
    # -------------------------------------------------------------- PIMENTÓN
    "Pimentón": {
        "nombre_cientifico": "Capsicum annuum L.",
        "descripcion": (
            "Se inicia con plantines. La cosecha empieza unos 3 meses después del trasplante y dura otros 1 a 2 meses. "
            "No tolera el agua en el cuello del tallo: se planta en lomos altos."
        ),
        "etapas": {
            1: "Preparar lomos altos, endurecer los plantines y trasplantar.",
            2: "En la primera semana se ve qué plantas prendieron y se reponen las fallas.",
            3: "Deshierbe, aporque y tutorado para sostener el peso de los frutos.",
            4: "El agua y los nutrientes van en aumento hasta el crecimiento de los frutos.",
            5: "Pulgones y mosca blanca transmiten virus; la tristeza mata plantas en pocos días.",
            6: "Cosecha en verde o en rojo, en varias pasadas.",
            7: "Seleccionar por tamaño y color y llenar las cajas.",
        },
        "actividades": {
            "Preparación del suelo y surcos": (
                "Arar y rastrear hasta dejar el suelo suelto.\n"
                "Incorporar abono orgánico descompuesto.\n"
                "Formar lomos o camellones altos con el surco de riego al costado.",
                "Plante en lomos altos: el agua no debe tocar el cuello de la planta.",
                "Entre surcos: 0,70 a 0,90 m\n"
                "Lomo alto = menos tristeza (Phytophthora)",
            ),
            "Endurecer los plantines": (
                "Una semana antes del trasplante, regar menos los plantines.\n"
                "Dejarlos más horas al sol y al aire libre.\n"
                "Regarlos bien el día anterior al trasplante.",
                "Si hizo almácigo propio, reduzca el riego unos días antes.",
                "Plantín listo: 10 a 15 cm de alto, con 4 a 6 hojas\n"
                "Un plantín endurecido sufre menos al trasplante",
                {"dosis": ""},
            ),
            "Trasplante con fertilización de fondo": (
                "Aplicar el fertilizante de fondo en el lomo y mezclarlo con la tierra.\n"
                "Hacer hoyos cada 30 a 40 cm en el lomo.\n"
                "Plantar sin enterrar el cuello más de lo que estaba en la bandeja.\n"
                "Regar enseguida.",
                "Trasplante en la tarde o en días nublados y riegue enseguida.",
                "Entre plantas: 0,30 a 0,40 m\n"
                "Plantín con 4 a 6 hojas y unos 15 cm\n"
                "Descartar plantines amarillos o con raíz negra",
            ),
            "Riego de prendimiento": (
                "Regar suave los primeros días después del trasplante.\n"
                "Mantener el lomo húmedo sin encharcar.",
                "Riegue suave y seguido hasta que las plantas prendan.",
                "El agua del surco no debe tapar el lomo",
            ),
            "Revisar prendimiento y replantar fallas": (
                "Recorrer los surcos y contar plantas secas o caídas.\n"
                "Reponer con plantines de reserva.\n"
                "Revisar el cuello de las plantas muertas.",
                "Reponga las fallas en la primera semana para que la parcela crezca pareja.",
                "Cuello negro o podrido: avisar al agrónomo",
            ),
            "Deshierbe": (
                "Sacar las malezas con azadón entre surcos y a mano cerca de las plantas.\n"
                "No herir el cuello ni las raíces.",
                "Las heridas en el cuello son entrada para enfermedades.",
                "Las malezas hospedan pulgones, mosca blanca y virus",
            ),
            "Aporque": (
                "Arrimar tierra al pie de la planta para afirmarla.\n"
                "Mantener el lomo alto y el surco de riego despejado.",
                "Aporque sin tapar el surco de riego.",
                "El aporque ayuda a que la planta no se caiga con el peso de los frutos",
            ),
            "Tutorado": (
                "Clavar estacas cada 3 a 4 m a lo largo del lomo.\n"
                "Tender pita a ambos lados de las plantas, a 30–40 cm del suelo.\n"
                "Agregar otra línea de pita más arriba cuando crezcan.",
                "Tutore antes de que las ramas se abran con el peso de los frutos.",
                "Ramas quebradas = frutos perdidos\n"
                "Frutos levantados del suelo = menos pudrición",
            ),
            "Primera fertilización complementaria": (
                "Aplicar el fertilizante al costado de las plantas.\n"
                "Taparlo con tierra.\n"
                "Regar enseguida.",
                "Aplique con el suelo húmedo.",
                "La necesidad de nutrientes sube desde el trasplante hasta la floración",
            ),
            "Segunda fertilización complementaria": (
                "Aplicar al costado de las plantas cuando haya frutos cuajados.\n"
                "Tapar y regar.",
                "Con frutos creciendo, la planta necesita más potasio y calcio.",
                "La mayor necesidad de agua y nutrientes es durante el crecimiento de los frutos",
            ),
            "Monitoreo de pulgón y mosca blanca": (
                "Revisar los brotes nuevos y el envés de las hojas en 10 plantas.\n"
                "Colocar trampas amarillas pegajosas en los bordes.\n"
                "Arrancar las plantas con hojas arrugadas y en mosaico.\n"
                "Avisar si hay colonias en varios brotes.",
                "Controle los insectos a tiempo: transmiten virus que no tienen cura.",
                "Revisar cada semana\n"
                "Una planta con virus contagia a las vecinas por medio de los insectos",
            ),
            "Monitoreo de enfermedades": (
                "Buscar plantas que se marchitan de golpe (tristeza).\n"
                "Revisar frutos con manchas hundidas (antracnosis) y hojas con manchas negras (mancha bacteriana).\n"
                "Sacar del campo las plantas y frutos enfermos.",
                "Ante plantas que se marchitan de golpe, consulte el mismo día.",
                "La tristeza se esparce con el agua de riego\n"
                "No trabajar con el follaje mojado",
            ),
            "Inicio de cosecha": (
                "Cortar el fruto con tijera dejando parte del pedúnculo.\n"
                "En verde: cuando está firme, brillante y de tamaño completo.\n"
                "En rojo: cuando está coloreado casi por completo.",
                "Corte con tijera: arrancar el fruto quiebra las ramas.",
                "Pasadas de cosecha cada 7 a 15 días\n"
                "La cosecha puede durar unos 3 meses en campo",
            ),
            "Fin de cosecha": (
                "Hacer la última pasada.\n"
                "Arrancar y sacar los restos del cultivo.\n"
                "Recoger estacas y pita.",
                "Saque los restos: guardan virus, insectos y hongos para la próxima siembra.",
                "No plantar pimentón, tomate ni papa en la misma parcela al siguiente ciclo",
            ),
            "Selección y clasificación": (
                "Separar por tamaño y color.\n"
                "Descartar frutos golpeados, manchados o blandos.\n"
                "Llenar cajas limpias, sin apretar.",
                "Mantenga la cosecha a la sombra hasta la venta.",
                "Cajas de 10 a 12 kg o de 20 a 22 kg, según el mercado",
            ),
        },
    },
    # ---------------------------------------------------------------- TOMATE
    "Tomate": {
        "nombre_cientifico": "Solanum lycopersicum L.",
        "descripcion": (
            "Se inicia con plantines. La cosecha empieza a los 75 a 90 días del trasplante. "
            "Necesita tutorado, desbrote y riego parejo."
        ),
        "etapas": {
            1: "Preparar surcos, endurecer los plantines y trasplantar.",
            2: "Revisar en la primera semana qué plantas prendieron.",
            3: "Tutorado, deshierbe, aporque y desbrote semanal.",
            4: "Riego regular y parejo: los cambios bruscos causan la pudrición apical.",
            5: "La polilla del tomate (Tuta) y la mosca blanca son las plagas principales.",
            6: "Cosecha en estado pintón o maduro, varias veces por semana.",
            7: "Seleccionar por tamaño y madurez y llenar cajas limpias.",
        },
        "actividades": {
            "Preparación del suelo y surcos": (
                "Arar y rastrear hasta dejar el suelo suelto.\n"
                "Incorporar abono orgánico descompuesto.\n"
                "Surcar a 1,0–1,2 m.",
                "Elija una parcela donde no hubo tomate, papa ni pimentón el ciclo anterior.",
                "Entre surcos: 1,0 a 1,2 m\n"
                "Suelos con marchitez bacteriana: no plantar tomate",
            ),
            "Endurecer los plantines": (
                "Una semana antes del trasplante, regar menos los plantines.\n"
                "Dejarlos más horas al sol y al aire.\n"
                "Regarlos bien el día anterior al trasplante.",
                "Un plantín endurecido prende mejor en el campo.",
                "Plantín listo: 10 a 15 cm, con 4 a 5 hojas verdaderas\n"
                "Tallo grueso y hojas verde oscuro",
                {"dosis": ""},
            ),
            "Trasplante con fertilización de fondo": (
                "Aplicar el fertilizante de fondo y mezclarlo con la tierra.\n"
                "Hacer hoyos cada 40 a 50 cm.\n"
                "Plantar y apretar la tierra alrededor del plantín.\n"
                "Regar enseguida.",
                "Trasplante en la tarde y riegue enseguida.",
                "Entre plantas: 0,40 a 0,50 m\n"
                "Descartar plantines amarillos o con manchas",
            ),
            "Riego de prendimiento": (
                "Regar suave los primeros días.\n"
                "Mantener el suelo húmedo sin encharcar.",
                "Riegue al pie de la planta sin mojar las hojas.",
                "Las primeras 2 semanas el suelo no debe secarse",
            ),
            "Revisar prendimiento y replantar fallas": (
                "Recorrer los surcos y contar plantas secas o caídas.\n"
                "Reponer con plantines de reserva.\n"
                "Anotar las fallas.",
                "Reponga en la primera semana para que todo madure parejo.",
                "Planta marchita con el tallo verde: avisar (puede ser marchitez bacteriana)",
            ),
            "Tutorado": (
                "Clavar estacas firmes cada 2 a 3 m.\n"
                "Tender alambre arriba, a 1,6–1,8 m.\n"
                "Bajar una pita hasta cada planta y enrollarla en el tallo a medida que crece.",
                "Tutore temprano, antes de que la planta se tumbe.",
                "Altura del alambre: 1,6 a 1,8 m\n"
                "Planta tutorada: frutos limpios y menos enfermedades",
            ),
            "Deshierbe y aporque": (
                "Sacar las malezas con azadón.\n"
                "Arrimar tierra al pie para afirmar la planta.\n"
                "Dejar libre el surco de riego.",
                "Deshierbe con suelo húmedo, sin herir los tallos.",
                "Las malezas hospedan mosca blanca y Tuta",
            ),
            "Poda y desbrote": (
                "Quitar los brotes que salen entre la hoja y el tallo (chupones) cuando miden menos de 5 cm.\n"
                "Dejar la planta a 1 o 2 tallos principales.\n"
                "Quitar las hojas de abajo que tocan el suelo.\n"
                "Hacerlo en mañanas soleadas y desinfectar la tijera.",
                "Quite los brotes laterales (chupones) cada semana.",
                "Desbrotar cada semana\n"
                "Conducir a 1 o 2 tallos\n"
                "Herida seca rápido = menos moho gris",
            ),
            "Primera fertilización complementaria": (
                "Aplicar el fertilizante al costado de las plantas.\n"
                "Taparlo con tierra.\n"
                "Regar enseguida.",
                "Aplique al inicio de la floración.",
                "Exceso de nitrógeno = mucha hoja y pocos frutos",
            ),
            "Segunda fertilización complementaria": (
                "Aplicar cuando estén cuajados los primeros racimos.\n"
                "Tapar y regar.",
                "Con frutos creciendo, la planta necesita más potasio y calcio.",
                "Calcio y riego parejo previenen la pudrición apical",
            ),
            "Monitoreo de polilla del tomate (Tuta) y mosca blanca": (
                "Revisar las trampas de feromona cada 3 días y anotar cuántas polillas hay.\n"
                "Buscar galerías transparentes en las hojas y agujeros en frutos y brotes.\n"
                "Revisar el envés de las hojas de arriba buscando mosca blanca.\n"
                "Sacar las hojas minadas en bolsa cerrada y avisar si hay daño.",
                "Controle a tiempo: la Tuta puede arruinar la mitad o más de la cosecha.",
                "Trampas de feromona: 1 a 2 por hectárea, desde antes del trasplante\n"
                "Cambiar la feromona cada 30 días\n"
                "Trampas amarillas para la mosca blanca",
            ),
            "Monitoreo de tizón y otras enfermedades": (
                "Revisar las hojas de abajo buscando manchas con anillos (tizón temprano).\n"
                "Buscar moho gris en frutos y flores con tiempo húmedo.\n"
                "Sacar foto y consultar al ver las primeras manchas.",
                "Quite las hojas bajas manchadas y sáquelas de la parcela.",
                "Las enfermedades avanzan con humedad y follaje mojado\n"
                "Revisar cada semana",
            ),
            "Inicio de cosecha": (
                "Cosechar los frutos que empiezan a cambiar de color (pintones) o maduros, según el mercado.\n"
                "Girar el fruto para soltarlo sin dañar el racimo.\n"
                "Poner los frutos a la sombra en cajas limpias.",
                "Coseche en estado pintón si el mercado está lejos.",
                "Primera cosecha: 75 a 90 días después del trasplante\n"
                "Cosechar 2 a 3 veces por semana",
            ),
            "Fin de cosecha": (
                "Hacer la última pasada.\n"
                "Arrancar y sacar los restos del cultivo.\n"
                "Recoger estacas, alambre y pita.",
                "Saque los restos: guardan Tuta, mosca blanca y enfermedades.",
                "No plantar tomate, papa ni pimentón en la misma parcela al siguiente ciclo",
            ),
            "Selección y clasificación": (
                "Separar por tamaño y madurez.\n"
                "Descartar frutos rajados, golpeados o con manchas.\n"
                "Llenar las cajas sin apretar.",
                "Mantenga las cajas a la sombra y no las apile demasiado alto.",
                "Fruto firme, sano y parejo = mejor precio",
            ),
        },
    },
}

# La ficha "Pudrición blanda y nematodos del nudo" mezclaba una bacteria y un nematodo:
# se reemplaza por estas dos fichas separadas.
FICHA_MEZCLADA = ("Zanahoria", "Pudrición blanda y nematodos del nudo")
FICHAS_ZANAHORIA = [
    {
        "nombre": "Pudrición blanda bacteriana",
        "slug": "pudricion-blanda-bacteriana-zanahoria",
        "nombre_cientifico": "Pectobacterium carotovorum",
        "tipo": "bacteria",
        "gravedad": "media",
        "parte_afectada": "raiz",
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
        "nombre": "Nematodo del nudo (agallas en la raíz)",
        "slug": "nematodo-nudo-zanahoria",
        "nombre_cientifico": "Meloidogyne spp.",
        "tipo": "plaga",
        "gravedad": "media",
        "parte_afectada": "raiz",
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
]
