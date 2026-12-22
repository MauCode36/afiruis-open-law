#!/usr/bin/env python3
"""
Script de carga de datos demo (Mini-Corpus Jurídico Boliviano) para AFIRUIS — Open Law Bolivia.
Idempotente: seguro de ejecutar múltiples veces mediante ON CONFLICT DO NOTHING y verificación previa.

Por defecto funciona de inmediato con búsqueda léxica BM25 (Spanish) sin requerir API Keys.
Opcionalmente, con `--embed`, genera vectores de 1536 dimensiones usando `get_embeddings()`.

Uso:
    python scripts/seed_demo.py
    python scripts/seed_demo.py --embed
"""

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import psycopg
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb

# Asegurar que la raíz de jurisprudencia-mcp esté en sys.path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config import DB_URI, OPENAI_API_KEY, get_embeddings  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


DEMO_NORMAS: List[Dict[str, Any]] = [
    {
        "id_lexivox": "BO-DL-12760",
        "codigo": "Código Civil",
        "titulo": "Código Civil de Bolivia (Decreto Ley N° 12760)",
        "tipo": "Código",
        "materia": "Civil",
        "fecha_promulgacion": "1975-08-06",
        "url_oficial": "https://www.lexivox.org/norms/BO-DL-12760.html",
        "articulos": [
            {
                "numero_articulo": "92",
                "titulo_articulo": "Sucesor en la posesión y conjunción de posesiones",
                "jerarquia_texto": "Libro Segundo > Título II > Capítulo I > De la posesión",
                "contenido_texto": (
                    "Artículo 92.- (SUCESOR EN LA POSESIÓN Y CONJUNCIÓN DE POSESIONES). "
                    "I. El sucesor a título universal continúa la posesión de su causante desde que se abre "
                    "la sucesión, a menos que renuncie a la herencia. "
                    "II. El sucesor a título particular puede agregar a su propia posesión la de su causante "
                    "o causantes."
                ),
                "estado_vigencia": "VIGENTE",
                "modificado_por": None,
                "nota_vigencia": None,
            },
            {
                "numero_articulo": "138",
                "titulo_articulo": "Usucapión decenal o extraordinaria",
                "jerarquia_texto": "Libro Segundo > Título III > Capítulo II > De la usucapión",
                "contenido_texto": (
                    "Artículo 138.- (USUCAPIÓN DECENAL O EXTRAORDINARIA). "
                    "La propiedad de un bien inmueble se adquiere también por sólo la posesión continuada "
                    "durante diez años."
                ),
                "estado_vigencia": "VIGENTE",
                "modificado_por": None,
                "nota_vigencia": None,
            },
            {
                "numero_articulo": "552",
                "titulo_articulo": "Imprescriptibilidad de la acción de nulidad",
                "jerarquia_texto": "Libro Tercero > Parte Segunda > Título I > Capítulo VII > De la nulidad y anulabilidad del contrato",
                "contenido_texto": (
                    "Artículo 552.- (IMPRESCRIPTIBILIDAD DE LA ACCIÓN DE NULIDAD). "
                    "La acción para demandar la nulidad de un contrato es imprescriptible."
                ),
                "estado_vigencia": "VIGENTE",
                "modificado_por": None,
                "nota_vigencia": None,
            },
            {
                "numero_articulo": "556",
                "titulo_articulo": "Prescriptibilidad de la acción de anulabilidad",
                "jerarquia_texto": "Libro Tercero > Parte Segunda > Título I > Capítulo VII > De la nulidad y anulabilidad del contrato",
                "contenido_texto": (
                    "Artículo 556.- (PRESCRIPTIBILIDAD DE LA ACCIÓN DE ANULABILIDAD). "
                    "I. La acción de anulación prescribe en el plazo de cinco años contados desde el día en que "
                    "se concluyó el contrato. "
                    "II. Se exceptúan los casos de incapacidad en los cuales corre a partir del día en que "
                    "se levanta la interdicción o el menor cumple la mayoría de edad, y los casos de vicios del "
                    "consentimiento en los cuales corre desde que cesa la violencia o se descubre el error o el dolo."
                ),
                "estado_vigencia": "VIGENTE",
                "modificado_por": None,
                "nota_vigencia": None,
            },
        ],
    },
    {
        "id_lexivox": "BO-DS-28699",
        "codigo": "DS 28699",
        "titulo": "Decreto Supremo N° 28699 — Reglamentación de la Ley General del Trabajo y Estabilidad Laboral",
        "tipo": "Decreto Supremo",
        "materia": "Laboral",
        "fecha_promulgacion": "2006-05-01",
        "url_oficial": "https://www.lexivox.org/norms/BO-DS-28699.html",
        "articulos": [
            {
                "numero_articulo": "9",
                "titulo_articulo": "Despidos y pago de finiquito en 15 días",
                "jerarquia_texto": "Decreto Supremo N° 28699 > Disposiciones sobre Beneficios Sociales",
                "contenido_texto": (
                    "Artículo 9.- (DESPIDOS). "
                    "I. En caso de producirse el despido del trabajador el empleador deberá cancelar en el plazo "
                    "impostergable de quince (15) días calendario el finiquito correspondiente a sueldos devengados, "
                    "indemnización y todos los derechos que correspondan; pasado el plazo indicado y para efectos de "
                    "mantenimiento de valor correspondiente, el pago de dicho monto será calculado y actualizado en "
                    "base a la variación de la Unidad de Fomento a la Vivienda - UFV's, desde la fecha de despido "
                    "del trabajador asalariado hasta el día anterior a la fecha en que se realice el pago del finiquito. "
                    "II. En caso que el empleador incumpla su obligación en el plazo establecido en el presente artículo, "
                    "pagará una multa en beneficio del trabajador consistente en el 30% del monto total a cancelar, "
                    "incluyendo el mantenimiento de valor."
                ),
                "estado_vigencia": "VIGENTE",
                "modificado_por": None,
                "nota_vigencia": None,
            },
            {
                "numero_articulo": "10",
                "titulo_articulo": "Beneficios sociales o reincorporación",
                "jerarquia_texto": "Decreto Supremo N° 28699 > Estabilidad Laboral",
                "contenido_texto": (
                    "Artículo 10.- (BENEFICIOS SOCIALES O REINCORPORACIÓN). "
                    "I. Cuando el trabajador sea despedido por causas no contempladas en el Artículo 16 de la Ley "
                    "General del Trabajo, podrá optar por el pago de los beneficios sociales o por su reincorporación."
                ),
                "estado_vigencia": "VIGENTE",
                "modificado_por": None,
                "nota_vigencia": None,
            },
        ],
    },
    {
        "id_lexivox": "BO-L-1970",
        "codigo": "Ley 1970",
        "titulo": "Código de Procedimiento Penal (Ley N° 1970, con modificaciones de la Ley N° 1173)",
        "tipo": "Ley",
        "materia": "Penal",
        "fecha_promulgacion": "1999-03-25",
        "url_oficial": "https://www.lexivox.org/norms/BO-L-1970.html",
        "articulos": [
            {
                "numero_articulo": "233",
                "titulo_articulo": "Requisitos para la detención preventiva",
                "jerarquia_texto": "Primera Parte > Libro Quinto > Título II > Capítulo II > Medidas Cautelares Personales",
                "contenido_texto": (
                    "Artículo 233.- (REQUISITOS PARA LA DETENCIÓN PREVENTIVA). "
                    "La detención preventiva únicamente será impuesta cuando las demás medidas cautelares personales "
                    "sean insuficientes para asegurar la presencia del imputado y el no entorpecimiento de la "
                    "averiguación del hecho. Será aplicable siempre previa imputación formal y a pedido del fiscal "
                    "o la víctima, aunque no se hubiera constituido en querellante, quienes deberán fundamentar y "
                    "acreditar en audiencia pública los siguientes extremos: 1) La existencia de elementos de "
                    "convicción suficientes para sostener que el imputado es, con probabilidad, autor o partícipe "
                    "de un hecho punible; 2) La existencia de elementos de convicción suficientes de que el imputado "
                    "no se someterá al proceso u obstaculizará la averiguación de la verdad; y 3) El plazo de "
                    "duración de la detención preventiva solicitada y los actos investigativos que realizará."
                ),
                "estado_vigencia": "MODIFICADO",
                "modificado_por": "Ley N° 1173",
                "nota_vigencia": "Modificado por el Art. 11 de la Ley N° 1173 de Abreviación Procesal Penal (03/05/2019).",
            },
            {
                "numero_articulo": "239",
                "titulo_articulo": "Cesación de las medidas cautelares personales",
                "jerarquia_texto": "Primera Parte > Libro Quinto > Título II > Capítulo II > Medidas Cautelares Personales",
                "contenido_texto": (
                    "Artículo 239.- (CESACIÓN DE LAS MEDIDAS CAUTELARES PERSONALES). "
                    "Las medidas cautelares personales cesarán por el cumplimiento de alguna de las siguientes causales: "
                    "1) Cuando nuevos elementos demuestren que no concurren los motivos que la fundaron o tornen "
                    "conveniente que sea sustituida por otra medida; "
                    "2) Cuando su duración exceda el mínimo legal de la pena establecida para el delito más grave "
                    "que se juzga; "
                    "3) Cuando su duración exceda de doce (12) meses sin que se haya dictado acusación o de "
                    "veinticuatro (24) meses sin que se hubiera dictado sentencia, excepto en delitos de corrupción, "
                    "seguridad del Estado, feminicidio, asesinato, violación a infante, niña, niño o adolescente, "
                    "e infanticidio; "
                    "4) Cuando la persona privada de libertad acredite que se encuentra con enfermedad grave o en "
                    "estado terminal."
                ),
                "estado_vigencia": "MODIFICADO",
                "modificado_por": "Ley N° 1173",
                "nota_vigencia": "Modificado por el Art. 12 de la Ley N° 1173 de Abreviación Procesal Penal (03/05/2019).",
            },
        ],
    },
    {
        "id_lexivox": "BO-L-N603",
        "codigo": "Ley 603",
        "titulo": "Código de las Familias y del Proceso Familiar (Ley N° 603)",
        "tipo": "Código",
        "materia": "Familia",
        "fecha_promulgacion": "2014-11-19",
        "url_oficial": "https://www.lexivox.org/norms/BO-L-N603.html",
        "articulos": [
            {
                "numero_articulo": "116",
                "titulo_articulo": "Fijación de la asistencia familiar",
                "jerarquia_texto": "Libro Primero > Título VI > Capítulo Único > Asistencia Familiar",
                "contenido_texto": (
                    "Artículo 116.- (FIJACIÓN DE LA ASISTENCIA FAMILIAR). "
                    "I. La asistencia familiar se determina en proporción a las necesidades de la persona beneficiaria "
                    "y a los recursos económicos y posibilidades de quien o quienes deban prestarla, y será ajustable "
                    "según la variación de estas condiciones. "
                    "IV. En los casos en que exista un ingreso mensual igual o menor al salario mínimo nacional o no "
                    "exista ingreso fijo acreditado, el monto calificado no podrá ser menor al veinte por ciento (20%) "
                    "del salario mínimo nacional, y se incrementará si existiere más de una beneficiaria o beneficiario."
                ),
                "estado_vigencia": "VIGENTE",
                "modificado_por": None,
                "nota_vigencia": None,
            },
            {
                "numero_articulo": "127",
                "titulo_articulo": "Apremio corporal e hipoteca legal",
                "jerarquia_texto": "Libro Primero > Título VI > Capítulo Único > Asistencia Familiar",
                "contenido_texto": (
                    "Artículo 127.- (APREMIO CORPORAL E HIPOTECA LEGAL). "
                    "I. La obligación de asistencia familiar es de interés social. Su oportuno suministro no puede "
                    "diferirse por recurso o procedimiento alguno, bajo responsabilidad de la autoridad judicial. "
                    "II. Cuando la o el obligado haya incumplido el pago de la asistencia familiar, a petición de parte, "
                    "la autoridad judicial ordenará el apremio corporal hasta seis (6) meses, y en su caso podrá ordenar "
                    "el allanamiento del domicilio en el que se encuentre la o el obligado. Para el cumplimiento del "
                    "apremio corporal se podrá solicitar el arraigo de la o el obligado."
                ),
                "estado_vigencia": "VIGENTE",
                "modificado_por": None,
                "nota_vigencia": None,
            },
        ],
    },
]


DEMO_RESOLUCIONES: List[Dict[str, Any]] = [
    {
        "id_origen": 900001,
        "fuente": "tsj",
        "nro_resolucion": "AS/0120/2021",
        "tipo_resolucion": "Auto Supremo",
        "fecha_emision": "2021-02-18",
        "sala": "Sala Civil",
        "materia": "Civil",
        "departamento": "Cochabamba",
        "forma_resolucion": "Infundado",
        "magistrado": "Sala Civil TSJ (Demo)",
        "nro_expediente": "CB-104-20-S",
        "demandante": "Juana Pérez (Demo)",
        "demandado": "Carlos Mamani (Demo)",
        "proceso": "Ordinario de Usucapión Decenal",
        "nodo_id": 1002,
        "ficha": {
            "numero_ficha": 1,
            "descriptor": ["USUCAPIÓN DECENAL", "POSESIÓN CONTINUADA", "CONJUNCIÓN DE POSESIONES"],
            "restrictor": "Requisitos de la usucapión decenal extraordinaria y conjunción de posesiones (Arts. 92 y 138 CC)",
            "tipo_jurisprudencia": "Reiteradora",
            "maxima": (
                "Para la procedencia de la usucapión decenal prevista en el art. 138 del Código Civil, "
                "el actor debe demostrar una posesión pública, pacífica, continuada e ininterrumpida durante "
                "diez años con animus domini, pudiendo sumar la posesión de su causante conforme al art. 92 del Código Civil."
            ),
            "ratio_decidendi": (
                "El Tribunal Supremo de Justicia reitera que la usucapión extraordinaria o decenal regulada por el "
                "artículo 138 del Código Civil exige la concurrencia copulativa del corpus y el animus domini durante "
                "el transcurso continuo de diez años, sin requerir justo título ni buena fe. Asimismo, conforme al "
                "artículo 92 parágrafo II del Código Civil, el sucesor a título particular está facultado para agregar "
                "a su propia posesión la de su causante siempre que ambas posesiones reúnan los caracteres legales de "
                "ser públicas, pacíficas e ininterrumpidas."
            ),
            "sintesis": "Resolución demostrativa sobre requisitos de usucapión decenal y conjunción de posesiones en materia civil.",
            "precedente": "AS/0220/2018",
        },
    },
    {
        "id_origen": 900002,
        "fuente": "tsj",
        "nro_resolucion": "AS/0415/2020",
        "tipo_resolucion": "Auto Supremo",
        "fecha_emision": "2020-09-14",
        "sala": "Sala Civil",
        "materia": "Civil",
        "departamento": "La Paz",
        "forma_resolucion": "Casando",
        "magistrado": "Sala Civil TSJ (Demo)",
        "nro_expediente": "LP-210-19-S",
        "demandante": "Luis Quispe (Demo)",
        "demandado": "Empresa Constructora Andina SRL (Demo)",
        "proceso": "Ordinario de Nulidad de Contrato",
        "nodo_id": 1001,
        "ficha": {
            "numero_ficha": 1,
            "descriptor": ["NULIDAD DE CONTRATO", "ANULABILIDAD", "PRESCRIPCIÓN QUINQUENAL"],
            "restrictor": "Diferenciación dogmática entre nulidad imprescriptible y anulabilidad prescriptible (Arts. 552 y 556 CC)",
            "tipo_jurisprudencia": "Moduladora",
            "maxima": (
                "La acción de nulidad contractual fundada en causales de orden público es imprescriptible conforme al "
                "art. 552 del Código Civil, mientras que los vicios del consentimiento y la incapacidad configuran "
                "causales de anulabilidad sujetas al plazo de prescripción de cinco años del art. 556 del mismo cuerpo legal."
            ),
            "ratio_decidendi": (
                "Resulta jurídicamente erróneo confundir las causales de nulidad absoluta con las de anulabilidad. "
                "Conforme al artículo 552 del Código Civil, la acción para demandar la nulidad de un contrato por falta "
                "de objeto, causa ilícita o contravención al orden público es imprescriptible. Por el contrario, cuando se "
                "invocan vicios del consentimiento (error, dolo o violencia) o incapacidad relativa, corresponde la "
                "acción de anulabilidad cuya prescripción quinquenal opera según el artículo 556 del Código Civil."
            ),
            "sintesis": "Resolución demostrativa que distingue nulidad imprescriptible de anulabilidad quinquenal.",
            "precedente": "AS/0115/2017",
        },
    },
    {
        "id_origen": 900003,
        "fuente": "tsj",
        "nro_resolucion": "AS/0088/2022",
        "tipo_resolucion": "Auto Supremo",
        "fecha_emision": "2022-03-10",
        "sala": "Sala Contenciosa, Contenciosa Administrativa, Social y Administrativa Segunda",
        "materia": "Social",
        "departamento": "Santa Cruz",
        "forma_resolucion": "Infundado",
        "magistrado": "Sala Social TSJ (Demo)",
        "nro_expediente": "SC-045-21-S",
        "demandante": "María Torrez (Demo)",
        "demandado": "Comercializadora Oriente S.A. (Demo)",
        "proceso": "Social por Pago de Beneficios Sociales y Multa",
        "nodo_id": 2001,
        "ficha": {
            "numero_ficha": 1,
            "descriptor": ["BENEFICIOS SOCIALES", "FINIQUITO", "MULTA DEL 30 POR CIENTO", "DS 28699"],
            "restrictor": "Obligatoriedad del pago de finiquito en 15 días calendario y multa del 30% por mora patronal",
            "tipo_jurisprudencia": "Reiteradora",
            "maxima": (
                "Conforme al art. 9 del Decreto Supremo N° 28699, el incumplimiento del empleador en cancelar el "
                "finiquito dentro del plazo impostergable de 15 días calendario desde la desvinculación activa "
                "automáticamente la actualización en UFV y la multa del 30% en favor del trabajador."
            ),
            "ratio_decidendi": (
                "En virtud del principio protector y de irrenunciabilidad de los derechos laborales, el artículo 9 del "
                "Decreto Supremo N° 28699 establece el plazo perentorio e impostergable de quince (15) días calendario "
                "para el pago del finiquito por beneficios sociales tras el despido o retiro. Transcurrido dicho término "
                "sin pago efectivo o consignación judicial oportuna, corresponde aplicar el mantenimiento de valor en "
                "Unidades de Fomento a la Vivienda (UFV) más la multa del treinta por ciento (30%) sobre el total."
            ),
            "sintesis": "Resolución demostrativa laboral sobre plazo de 15 días para pago de finiquito y multa del 30%.",
            "precedente": "AS/0301/2019",
        },
    },
    {
        "id_origen": 900004,
        "fuente": "tsj",
        "nro_resolucion": "AS/0210/2021",
        "tipo_resolucion": "Auto Supremo",
        "fecha_emision": "2021-05-22",
        "sala": "Sala Penal",
        "materia": "Penal",
        "departamento": "Chuquisaca",
        "forma_resolucion": "Infundado",
        "magistrado": "Sala Penal TSJ (Demo)",
        "nro_expediente": "CH-089-20-P",
        "demandante": "Ministerio Público (Demo)",
        "demandado": "Roberto Flores (Demo)",
        "proceso": "Penal — Incidente de Cesación a la Detención Preventiva",
        "nodo_id": 3001,
        "ficha": {
            "numero_ficha": 1,
            "descriptor": ["DETENCIÓN PREVENTIVA", "CESACIÓN", "LEY 1173", "PELIGROS PROCESALES"],
            "restrictor": "Carga probatoria y nuevos elementos para la cesación de la detención preventiva (Art. 239 CPP)",
            "tipo_jurisprudencia": "Reiteradora",
            "maxima": (
                "La cesación de la detención preventiva al amparo del art. 239 numeral 1 del Código de Procedimiento "
                "Penal modificado por la Ley N° 1173 exige valorar integralmente los nuevos elementos que desvirtúen "
                "los riesgos procesales de fuga u obstaculización inicialmente acreditados."
            ),
            "ratio_decidendi": (
                "Con las reformas introducidas por la Ley N° 1173 al Código de Procedimiento Penal (Ley N° 1970), "
                "la detención preventiva reviste carácter estrictamente excepcional y temporal. Cuando el imputado "
                "solicita su cesación invocando el artículo 239 numeral 1, la autoridad jurisdiccional debe realizar "
                "una valoración integral y motivada de los nuevos elementos aportados (arraigo domiciliar, laboral y "
                "familiar) verificando si persisten o han sido enervados los peligros procesales del artículo 233."
            ),
            "sintesis": "Resolución demostrativa penal sobre cesación de detención preventiva y Ley 1173.",
            "precedente": "AS/0144/2020",
        },
    },
    {
        "id_origen": 900005,
        "fuente": "tcp",
        "nro_resolucion": "SCP 0450/2020-S3",
        "tipo_resolucion": "Sentencia Constitucional Plurinacional",
        "fecha_emision": "2020-08-25",
        "sala": "Sala Tercera",
        "materia": "Constitucional",
        "departamento": "Chuquisaca",
        "forma_resolucion": "Concede",
        "magistrado": "Sala Tercera TCP (Demo)",
        "nro_expediente": "33410-2020-67-AL",
        "demandante": "Accionante en Libertad (Demo)",
        "demandado": "Vocales Sala Penal (Demo)",
        "proceso": "Acción de Libertad",
        "nodo_id": None,
        "ficha": {
            "numero_ficha": 1,
            "descriptor": ["ACCIÓN DE LIBERTAD", "CESACIÓN DE DETENCIÓN PREVENTIVA", "DEBIDO PROCESO", "LEY 1173"],
            "restrictor": "Obligación de fundamentación y celeridad en audiencias de cesación de detención preventiva",
            "tipo_jurisprudencia": "Fundadora",
            "maxima": (
                "Las solicitudes de cesación a la detención preventiva previstas en el art. 239 del CPP deben ser "
                "tramitadas con la máxima celeridad y resueltas mediante auto debidamente fundamentado que analice "
                "cada nuevo elemento probatorio, bajo riesgo de lesionar el derecho a la libertad personal."
            ),
            "ratio_decidendi": (
                "El Tribunal Constitucional Plurinacional establece que en la tramitación de medidas cautelares "
                "bajo la Ley N° 1173, la dilación injustificada en el señalamiento de audiencia de cesación de "
                "detención preventiva o la emisión de resoluciones carentes de fundamentación sobre los nuevos "
                "elementos presentados conforme al artículo 239 del Código de Procedimiento Penal vulnera el derecho "
                "a la libertad física vinculado al debido proceso, habilitando la tutela vía Acción de Libertad."
            ),
            "sintesis": "Sentencia constitucional demostrativa sobre celeridad y motivación en cesación de detención preventiva.",
            "precedente": "SCP 0014/2020-S2",
        },
    },
    {
        "id_origen": 900006,
        "fuente": "tcp",
        "nro_resolucion": "SCP 0890/2021-S1",
        "tipo_resolucion": "Sentencia Constitucional Plurinacional",
        "fecha_emision": "2021-10-12",
        "sala": "Sala Primera",
        "materia": "Constitucional",
        "departamento": "Chuquisaca",
        "forma_resolucion": "Deniega",
        "magistrado": "Sala Primera TCP (Demo)",
        "nro_expediente": "39120-2021-79-AL",
        "demandante": "Obligado Asistencia Familiar (Demo)",
        "demandado": "Juez Público de Familia (Demo)",
        "proceso": "Acción de Libertad",
        "nodo_id": None,
        "ficha": {
            "numero_ficha": 1,
            "descriptor": ["ASISTENCIA FAMILIAR", "APREMIO CORPORAL", "LEY 603", "INTERÉS SUPERIOR DEL NIÑO"],
            "restrictor": "Validez del mandamiento de apremio corporal por incumplimiento de asistencia familiar (Art. 127 Ley 603)",
            "tipo_jurisprudencia": "Reiteradora",
            "maxima": (
                "El mandamiento de apremio corporal previsto en el art. 127 de la Ley N° 603 resulta constitucionalmente "
                "legítimo cuando se ha practicado previamente la liquidación de pensiones devengadas y la legal "
                "notificación e intimación de pago al obligado."
            ),
            "ratio_decidendi": (
                "Si bien la asistencia familiar goza de protección reforzada en resguardo del interés superior de "
                "niñas, niños y adolescentes, la restricción excepcional a la libertad mediante apremio corporal "
                "regulada en el artículo 127 del Código de las Familias y del Proceso Familiar (Ley N° 603) exige "
                "como presupuesto de validez que el juez de familia apruebe la liquidación de adeudos y notifique "
                "legalmente al obligado con la conminatoria de pago antes de librar el mandamiento de apremio."
            ),
            "sintesis": "Sentencia constitucional demostrativa sobre requisitos previos al apremio corporal en asistencia familiar.",
            "precedente": "SCP 0312/2018-S2",
        },
    },
]


DEMO_ARBOL_NODOS: List[Dict[str, Any]] = [
    {
        "id": 1001,
        "id_padre": None,
        "nombre": "Derecho Civil y Comercial",
        "materia_raiz": "Civil",
        "nivel": 1,
        "path_completo": "Derecho Civil y Comercial",
        "num_subnodos": 1,
    },
    {
        "id": 1002,
        "id_padre": 1001,
        "nombre": "Usucapión Decenal y Posesión",
        "materia_raiz": "Civil",
        "nivel": 2,
        "path_completo": "Derecho Civil y Comercial > Derechos Reales > Usucapión Decenal y Posesión",
        "num_subnodos": 0,
    },
    {
        "id": 2001,
        "id_padre": None,
        "nombre": "Derecho del Trabajo y Seguridad Social",
        "materia_raiz": "Trabajo",
        "nivel": 1,
        "path_completo": "Derecho del Trabajo y Seguridad Social > Beneficios Sociales > Finiquito y Multa 30%",
        "num_subnodos": 0,
    },
    {
        "id": 3001,
        "id_padre": None,
        "nombre": "Derecho Penal y Procesal Penal",
        "materia_raiz": "Penal",
        "nivel": 1,
        "path_completo": "Derecho Penal y Procesal Penal > Medidas Cautelares > Cesación de Detención Preventiva",
        "num_subnodos": 0,
    },
]


def _can_use_embeddings() -> bool:
    """Verifica si hay una API key válida configurada para generar embeddings reales."""
    key = (OPENAI_API_KEY or "").strip()
    return bool(key) and key != "tu_api_key_aqui"


def _embed_texts(texts: List[str]) -> Optional[List[np.ndarray]]:
    """Genera embeddings en lote usando `get_embeddings()` de src.config."""
    if not texts:
        return []
    model = get_embeddings()
    vectors = model.embed_documents(texts)
    return [np.array(v, dtype=np.float32) for v in vectors]


def seed_demo(db_uri: str, use_embed: bool = False) -> None:
    """Puebla PostgreSQL con el mini-corpus boliviano de demostración de forma idempotente."""
    embed_active = False
    if use_embed:
        if _can_use_embeddings():
            embed_active = True
            print("[seed] Modo --embed activo: se generarán embeddings vía get_embeddings().")
        else:
            print(
                "[seed] Advertencia: --embed solicitado pero OPENAI_API_KEY no está configurada. "
                "Continuando solo con BM25 (sin embeddings)."
            )
    else:
        print("[seed] Modo BM25 (sin --embed): inserción rápida sin llamadas a API externa.")

    normas_insertadas = 0
    articulos_insertados = 0
    resoluciones_insertadas = 0
    fichas_insertadas = 0
    chunks_insertados = 0
    nodos_insertados = 0
    vinculos_insertados = 0

    with psycopg.connect(db_uri) as conn:
        register_vector(conn)

        with conn.cursor() as cur:
            # 1. Árbol Jurisprudencial TSJ (Nodos)
            for nodo in DEMO_ARBOL_NODOS:
                cur.execute(
                    """
                    INSERT INTO tsj_arbol_nodos (
                        id, id_padre, nombre, materia_raiz, nivel, path_completo, num_subnodos
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO NOTHING
                    RETURNING id;
                    """,
                    (
                        nodo["id"],
                        nodo["id_padre"],
                        nodo["nombre"],
                        nodo["materia_raiz"],
                        nodo["nivel"],
                        nodo["path_completo"],
                        nodo["num_subnodos"],
                    ),
                )
                if cur.fetchone():
                    nodos_insertados += 1

            # 2. Legislación Boliviana (Normas + Artículos)
            for norma in DEMO_NORMAS:
                articulos = norma["articulos"]
                cur.execute(
                    """
                    INSERT INTO normas (
                        id_lexivox, codigo, titulo, tipo, materia,
                        fecha_promulgacion, url_oficial, total_articulos, dcmi_metadata
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id_lexivox) DO NOTHING
                    RETURNING id;
                    """,
                    (
                        norma["id_lexivox"],
                        norma["codigo"],
                        norma["titulo"],
                        norma["tipo"],
                        norma["materia"],
                        norma["fecha_promulgacion"],
                        norma["url_oficial"],
                        len(articulos),
                        Jsonb({"demo": True, "fuente": "AFIRUIS Seed Demo"}),
                    ),
                )
                row = cur.fetchone()
                if row:
                    norma_id = row[0]
                    normas_insertadas += 1
                else:
                    cur.execute("SELECT id FROM normas WHERE id_lexivox = %s;", (norma["id_lexivox"],))
                    norma_id = cur.fetchone()[0]

                for art in articulos:
                    cur.execute(
                        """
                        SELECT id FROM normas_articulos
                        WHERE norma_id = %s AND numero_articulo = %s;
                        """,
                        (norma_id, art["numero_articulo"]),
                    )
                    if not cur.fetchone():
                        cur.execute(
                            """
                            INSERT INTO normas_articulos (
                                norma_id, codigo_norma, numero_articulo, titulo_articulo,
                                jerarquia_texto, contenido_texto, estado_vigencia,
                                modificado_por, nota_vigencia
                            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
                            """,
                            (
                                norma_id,
                                norma["codigo"],
                                art["numero_articulo"],
                                art["titulo_articulo"],
                                art["jerarquia_texto"],
                                art["contenido_texto"],
                                art["estado_vigencia"],
                                art["modificado_por"],
                                art["nota_vigencia"],
                            ),
                        )
                        articulos_insertados += 1

            # 3. Resoluciones, Fichas Doctrinales, Chunks y Vínculos al Árbol TSJ
            for res in DEMO_RESOLUCIONES:
                cur.execute(
                    """
                    INSERT INTO resoluciones (
                        id_origen, fuente, nro_resolucion, tipo_resolucion, fecha_emision,
                        sala, materia, departamento, forma_resolucion, magistrado,
                        nro_expediente, demandante, demandado, proceso,
                        tiene_html, tiene_contenido, estructura_detectada, num_fichas
                    ) VALUES (
                        %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s,
                        %s, %s, %s, %s,
                        %s, %s, %s, %s
                    )
                    ON CONFLICT (fuente, id_origen) DO NOTHING
                    RETURNING id;
                    """,
                    (
                        res["id_origen"],
                        res["fuente"],
                        res["nro_resolucion"],
                        res["tipo_resolucion"],
                        res["fecha_emision"],
                        res["sala"],
                        res["materia"],
                        res["departamento"],
                        res["forma_resolucion"],
                        res["magistrado"],
                        res["nro_expediente"],
                        res["demandante"],
                        res["demandado"],
                        res["proceso"],
                        False,
                        True,
                        True,
                        1,
                    ),
                )
                res_row = cur.fetchone()
                if res_row:
                    res_id = res_row[0]
                    resoluciones_insertadas += 1
                else:
                    cur.execute(
                        "SELECT id FROM resoluciones WHERE fuente = %s AND id_origen = %s;",
                        (res["fuente"], res["id_origen"]),
                    )
                    res_id = cur.fetchone()[0]

                ficha = res["ficha"]
                cur.execute(
                    """
                    SELECT id FROM fichas_jurisprudenciales
                    WHERE resolucion_id = %s AND numero_ficha = %s;
                    """,
                    (res_id, ficha["numero_ficha"]),
                )
                ficha_row = cur.fetchone()
                if ficha_row:
                    ficha_id = ficha_row[0]
                else:
                    cur.execute(
                        """
                        INSERT INTO fichas_jurisprudenciales (
                            resolucion_id, numero_ficha, descriptor, restrictor,
                            tipo_jurisprudencia, ratio_decidendi, maxima, sintesis,
                            precedente, metadata
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING id;
                        """,
                        (
                            res_id,
                            ficha["numero_ficha"],
                            ficha["descriptor"],
                            ficha["restrictor"],
                            ficha["tipo_jurisprudencia"],
                            ficha["ratio_decidendi"],
                            ficha["maxima"],
                            ficha["sintesis"],
                            ficha["precedente"],
                            Jsonb({"demo": True}),
                        ),
                    )
                    ficha_id = cur.fetchone()[0]
                    fichas_insertadas += 1

                origen_chunk = "tcp_ficha" if res["fuente"] == "tcp" else "ficha"
                cur.execute(
                    """
                    SELECT id FROM chunks
                    WHERE resolucion_id = %s AND ficha_id = %s AND origen_chunk = %s;
                    """,
                    (res_id, ficha_id, origen_chunk),
                )
                if not cur.fetchone():
                    texto_chunk = (
                        f"Resolución: {res['nro_resolucion']} ({res['tipo_resolucion']}) | "
                        f"Sala: {res['sala']} | Materia: {res['materia']} | "
                        f"Tipo: {ficha['tipo_jurisprudencia']}\n"
                        f"Descriptor: {', '.join(ficha['descriptor'])}\n"
                        f"Restrictor: {ficha['restrictor']}\n"
                        f"Máxima: {ficha['maxima']}\n"
                        f"Ratio Decidendi: {ficha['ratio_decidendi']}"
                    )
                    cur.execute(
                        """
                        INSERT INTO chunks (
                            resolucion_id, ficha_id, origen_chunk, seccion, texto, num_tokens_est
                        ) VALUES (%s, %s, %s, %s, %s, %s);
                        """,
                        (
                            res_id,
                            ficha_id,
                            origen_chunk,
                            "Doctrina / Ratio Decidendi",
                            texto_chunk,
                            max(1, len(texto_chunk) // 4),
                        ),
                    )
                    chunks_insertados += 1

                if res.get("nodo_id"):
                    cur.execute(
                        """
                        INSERT INTO tsj_resolucion_arbol (
                            nodo_id, id_resolucion_origen, nro_resolucion, fecha_emision,
                            sala, tipo_resolucion, magistrado, forma_resolucion, resolucion_id
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (nodo_id, id_resolucion_origen) DO NOTHING
                        RETURNING id;
                        """,
                        (
                            res["nodo_id"],
                            res["id_origen"],
                            res["nro_resolucion"],
                            res["fecha_emision"],
                            res["sala"],
                            res["tipo_resolucion"],
                            res["magistrado"],
                            res["forma_resolucion"],
                            res_id,
                        ),
                    )
                    if cur.fetchone():
                        vinculos_insertados += 1

            conn.commit()

            # 4. Opcional: generar embeddings reales si --embed fue pasado
            if embed_active:
                _populate_missing_embeddings(cur)
                conn.commit()

    print("=" * 64)
    print("AFIRUIS — Seed Demo Completado")
    print("=" * 64)
    print(f"  Normas nuevas              : {normas_insertadas}")
    print(f"  Artículos nuevos           : {articulos_insertados}")
    print(f"  Resoluciones nuevas        : {resoluciones_insertadas}")
    print(f"  Fichas nuevas              : {fichas_insertadas}")
    print(f"  Chunks nuevos              : {chunks_insertados}")
    print(f"  Nodos árbol TSJ nuevos     : {nodos_insertados}")
    print(f"  Vínculos árbol TSJ nuevos  : {vinculos_insertados}")
    print("=" * 64)


def _populate_missing_embeddings(cur: psycopg.Cursor[Any]) -> None:
    """Completa embeddings NULL en chunks, normas_articulos y tsj_arbol_nodos."""
    # A. Chunks
    cur.execute("SELECT id, texto FROM chunks WHERE embedding IS NULL;")
    chunk_rows = cur.fetchall()
    if chunk_rows:
        vecs = _embed_texts([r[1] for r in chunk_rows])
        if vecs:
            for (cid, _), vec in zip(chunk_rows, vecs):
                cur.execute("UPDATE chunks SET embedding = %s WHERE id = %s;", (vec, cid))
        print(f"[seed] Embeddings generados para {len(chunk_rows)} chunks.")

    # B. Artículos normativos
    cur.execute(
        """
        SELECT id, codigo_norma, jerarquia_texto, numero_articulo, titulo_articulo, contenido_texto
        FROM normas_articulos
        WHERE embedding IS NULL;
        """
    )
    art_rows = cur.fetchall()
    if art_rows:
        textos = [
            f"[{r[1]}] {r[2] or ''} - Artículo {r[3]}"
            + (f" ({r[4]}): " if r[4] else ": ")
            + r[5]
            for r in art_rows
        ]
        vecs = _embed_texts(textos)
        if vecs:
            for (aid, *_), vec in zip(art_rows, vecs):
                cur.execute("UPDATE normas_articulos SET embedding = %s WHERE id = %s;", (vec, aid))
        print(f"[seed] Embeddings generados para {len(art_rows)} artículos normativos.")

    # C. Nodos del Árbol TSJ
    cur.execute("SELECT id, path_completo, nombre FROM tsj_arbol_nodos WHERE embedding IS NULL;")
    nodo_rows = cur.fetchall()
    if nodo_rows:
        vecs = _embed_texts([f"{r[1]} - {r[2]}" for r in nodo_rows])
        if vecs:
            for (nid, *_), vec in zip(nodo_rows, vecs):
                cur.execute("UPDATE tsj_arbol_nodos SET embedding = %s WHERE id = %s;", (vec, nid))
        print(f"[seed] Embeddings generados para {len(nodo_rows)} nodos del árbol TSJ.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Carga el mini-corpus boliviano de demostración en PostgreSQL para AFIRUIS."
    )
    parser.add_argument(
        "--embed",
        action="store_true",
        help="Genera embeddings reales (1536d) usando get_embeddings() si OPENAI_API_KEY está configurada.",
    )
    parser.add_argument(
        "--db-uri",
        default=DB_URI,
        help="URI de conexión a PostgreSQL (por defecto toma DATABASE_URL de src.config).",
    )
    args = parser.parse_args()
    seed_demo(db_uri=args.db_uri, use_embed=args.embed)


if __name__ == "__main__":
    main()
