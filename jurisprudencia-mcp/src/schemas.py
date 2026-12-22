"""
Esquemas Pydantic para la estructuración y análisis dogmático de resoluciones judiciales.
"""

from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class RatioDecidendi(BaseModel):
    """Estructura del argumento jurídico medular y su desglose analítico."""
    argumento: str = Field(description="Argumento jurídico medular o principio de derecho fijado en la decisión.")
    desglose: Optional[List[str]] = Field(
        default_factory=list,
        description="Viñetas si el razonamiento es complejo o contiene múltiples premisas jurídicas."
    )

    @field_validator('desglose', mode='before')
    @classmethod
    def ensure_list_desglose(cls, v):
        if v is None:
            return []
        return v if isinstance(v, list) else [str(v)]

class ConciliacionFactica(BaseModel):
    """Auditoría de consistencia entre la máxima del relator y los hechos reales del fallo."""
    hay_discrepancia: bool = Field(
        default=False,
        description="True si la máxima del sumario judicial enuncia una regla o plazo diferente a los hechos reales juzgados en el cuerpo del fallo."
    )
    regla_abstracta_maxima: Optional[str] = Field(
        default=None,
        description="Regla o plazo enunciado de forma abstracta en la máxima o sumario (ej. 'La falta de pago que exceda los 15 días...')."
    )
    hechos_juzgados_reales: Optional[str] = Field(
        default=None,
        description="Los hechos fácticos concretos probados en el caso (ej. 'Impago prolongado y continuado de sueldos durante seis meses')."
    )
    matiz_reconciliacion: Optional[str] = Field(
        default=None,
        description="Matiz dogmático que reconcilia la aparente contradicción, explicando la diferencia entre la remisión legal abstracta y el hecho real juzgado."
    )

class AnalisisFallo(BaseModel):
    """Análisis dogmático estructurado y exhaustivo de una resolución judicial (TSJ o TCP)."""
    tribunal: str = Field(description="Tribunal emisor (ej. Tribunal Supremo de Justicia - Sala Civil, o Tribunal Constitucional Plurinacional - Sala Segunda).")
    tipo_numero_resolucion: str = Field(description="Tipo y número oficial de resolución (ej. Auto Supremo AS/0097/2020 o Sentencia Constitucional Plurinacional SCP 0001/2019-CDP).")
    fecha: str = Field(description="Fecha de emisión del fallo judicial.")
    magistrado: str = Field(description="Magistrado relator o indicar 'No especificado'.")
    partes_materia: str = Field(description="Partes procesales y materia del caso (ej. Demandante vs Demandado | Civil o Constitucional).")
    tesis_juridica_central: str = Field(description="Tesis jurídica o regla de derecho fijada por el tribunal.")
    problema_juridico: str = Field(description="Problema jurídico específico que aborda y resuelve el fallo.")
    ratio_decidendi: RatioDecidendi = Field(description="Razonamiento jurídico determinante de la decisión (Fundamento Jurídico vinculante).")
    conciliacion_factica: Optional[ConciliacionFactica] = Field(
        default=None,
        description="Conciliación dogmática entre la máxima sumaria de la ficha y los hechos concretos probados en el fallo."
    )
    obiter_dictum: Optional[str] = Field(
        default=None,
        description="Consideraciones accesorias o reflexiones no determinantes. Debe ser null si no figura en el fallo."
    )
    tipo_jurisprudencia: Optional[str] = Field(
        default=None,
        description="Clasificación dogmática oficial (ej. Fundadora, Reiteradora, Moduladora, Reconductora, Mutadora, Sistematizadora, Confirmadora, Indicativa)."
    )
    restrictor: Optional[str] = Field(
        default=None,
        description="Restrictor, máxima o supuesto fáctico específico de la ficha doctrinal."
    )
    link_oficial: Optional[str] = Field(
        default=None,
        description="Enlace oficial al visor interno o al portal de jurisprudencia (TSJ o TCP)."
    )
    decision: str = Field(description="Sentido y parte resolutiva del fallo (ej. Infundado, Casar, Anular obrados, Concede la tutela, Deniega la tutela).")
    normas_aplicadas: Optional[List[str]] = Field(
        default_factory=list,
        description="Leyes, códigos, CPE y artículos explícitamente citados y aplicados en el fallo."
    )
    fallos_relacionados: Optional[List[str]] = Field(
        default_factory=list,
        description="Otros autos supremos, sentencias constitucionales (SC/SCP) o precedentes citados en la resolución."
    )
    nro_resolucion_fuente: str = Field(
        description="Número de resolución de origen para trazabilidad y verificación de grounding (ej. AS/0097/2020 o SCP 0001/2019-CDP)."
    )

    @field_validator('normas_aplicadas', 'fallos_relacionados', mode='before')
    @classmethod
    def ensure_lists(cls, v):
        if v is None:
            return []
        return v if isinstance(v, list) else [str(v)]
