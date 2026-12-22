"""
Esquemas Pydantic para la API REST y Streaming SSE de AFIRUIS.
"""

from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Solicitud de consulta jurídica al asistente AFIRUIS."""
    query: str = Field(..., min_length=1, description="Pregunta o caso jurídico planteado por el usuario.")
    session_id: Optional[str] = Field(default=None, description="Identificador de sesión (thread_id) para mantener memoria multi-turno.")
    materia: Optional[str] = Field(default=None, description="Filtro opcional de materia procesal (Civil, Penal, Social, Constitucional).")

class JurisprudenciaSearchRequest(BaseModel):
    """Solicitud de búsqueda directa de precedentes en PostgreSQL."""
    query: str = Field(..., min_length=1, description="Texto o figura jurídica a buscar en fallos del TSJ.")
    materia: Optional[str] = Field(default=None, description="Filtro opcional de materia.")
    limit: int = Field(default=5, ge=1, le=20, description="Cantidad máxima de resultados a retornar.")

class LeyesSearchRequest(BaseModel):
    """Solicitud de búsqueda directa de legislación en Lexivox."""
    query: str = Field(..., min_length=1, description="Término normativo o artículo a buscar.")
    top_k: int = Field(default=5, ge=1, le=15, description="Número de normas a recuperar.")

class VerifiedCitation(BaseModel):
    """Cita oficial auditada en el proceso de Grounding."""
    cita: str = Field(description="Identificador de la resolución o norma citada (ej. AS/0097/2020).")
    estado: str = Field(description="Estado de verificación (VERIFICADA / NO_ENCONTRADA).")
    link: Optional[str] = Field(default=None, description="Enlace oficial directo al fallo o portal normativo.")

class ChatResponse(BaseModel):
    """Respuesta completa y estructurada del asistente AFIRUIS."""
    session_id: str = Field(description="ID de la sesión utilizada.")
    query: str = Field(description="Consulta original recibida.")
    contextualized_query: Optional[str] = Field(default=None, description="Consulta contextualizada con memoria histórica.")
    selected_nodes: List[str] = Field(default_factory=list, description="Nodos del grafo ejecutados para resolver la consulta.")
    final_answer: str = Field(description="Dictamen o respuesta final emitida por AFIRUIS con grounding.")
    grounding_passed: bool = Field(description="Indica si todas las citas pasaron la auditoría determinística.")
    verified_citations: List[VerifiedCitation] = Field(default_factory=list, description="Lista de citas contrastadas y verificadas.")
    jurisprudencia_count: int = Field(default=0, description="Cantidad de precedentes TSJ recuperados.")
    analisis_estructurado_count: int = Field(default=0, description="Cantidad de fallos descompuestos dogmáticamente.")
    leyes_count: int = Field(default=0, description="Cantidad de normas Lexivox consultadas.")
    node_durations: Optional[Dict[str, float]] = Field(default_factory=dict, description="Tiempos de ejecución por nodo en segundos.")
    errors: List[str] = Field(default_factory=list, description="Advertencias o errores no bloqueantes.")
    execution_time_seconds: float = Field(description="Tiempo total de procesamiento en segundos.")

class HealthResponse(BaseModel):
    """Estado de salud y componentes del sistema AFIRUIS."""
    status: str = Field(default="ok", description="Estado general del servicio.")
    version: str = Field(default="1.0.0", description="Versión de la API.")
    llm_provider: str = Field(description="Proveedor de LLM configurado.")
    llm_model: str = Field(description="Modelo LLM activo.")
    embedding_model: str = Field(description="Modelo de embeddings activo.")
    database_connected: bool = Field(description="Indica si la base de datos PostgreSQL está accesible.")
    registered_nodes: List[str] = Field(description="Nodos registrados en el StateGraph.")

class FichaJurisprudencialDetail(BaseModel):
    """Detalle de una ficha doctrinal asociada a la resolución."""
    numero_ficha: Optional[int] = Field(default=None, description="Número correlativo de ficha.")
    descriptor: Optional[str] = Field(default=None, description="Taxonomía y descriptores jurídicos.")
    restrictor: Optional[str] = Field(default=None, description="Restrictor temático específico.")
    tipo_jurisprudencia: Optional[str] = Field(default=None, description="Tipo de jurisprudencia (Integradora, Conceptual, etc.).")
    ratio_decidendi: Optional[str] = Field(default=None, description="Ratio Decidendi fijada en la decisión.")
    maxima: Optional[str] = Field(default=None, description="Máxima doctrinal.")
    sintesis: Optional[str] = Field(default=None, description="Síntesis del razonamiento.")
    precedente: Optional[str] = Field(default=None, description="Precedente judicial invocado.")

class JurisprudenciaContenidoRequest(BaseModel):
    """Solicitud de extracción de contenido por identificador o número de resolución."""
    identificador: str = Field(..., min_length=1, description="ID numérico o número de resolución (ej. '1', '59343', 'AS/0355/2020').")

class JurisprudenciaContenidoResponse(BaseModel):
    """Respuesta con el contenido íntegro y fragmento HTML/Texto de la resolución."""
    id: int = Field(description="ID del documento.")
    id_origen: int = Field(description="ID de origen en repositorio oficial.")
    resolucion_db_id: Optional[int] = Field(default=None, description="ID en tabla resoluciones de PostgreSQL.")
    nro_resolucion: str = Field(description="Número oficial de resolución (ej. AS/0355/2020).")
    tipo_resolucion: Optional[str] = Field(default=None, description="Tipo de fallo judicial.")
    fecha_emision: Optional[str] = Field(default=None, description="Fecha de emisión de la resolución.")
    sala: Optional[str] = Field(default=None, description="Sala o Tribunal emisor.")
    materia: Optional[str] = Field(default=None, description="Materia del proceso.")
    departamento: Optional[str] = Field(default=None, description="Distrito o departamento judicial.")
    forma_resolucion: Optional[str] = Field(default=None, description="Forma de resolución (ej. Infundado, Casa, Anula obrados).")
    magistrado: Optional[str] = Field(default=None, description="Magistrado relator.")
    demandante: Optional[str] = Field(default=None, description="Parte demandante.")
    demandado: Optional[str] = Field(default=None, description="Parte demandada.")
    proceso: Optional[str] = Field(default=None, description="Tipo de proceso judicial.")
    tiene_html: bool = Field(description="Indica si la fuente original fue almacenada en formato HTML.")
    contenido_tipo: str = Field(description="Tipo de contenido normalizado: 'html' o 'plain'.")
    html_part: str = Field(description="Fragmento HTML formateado y limpio listo para renderizado frontend.")
    plain_text: str = Field(description="Texto plano limpio sin etiquetas HTML.")
    markdown: Optional[str] = Field(default=None, description="Versión estructurada en Markdown si está disponible.")
    num_fichas: int = Field(default=0, description="Cantidad de fichas jurisprudenciales.")
    fichas: List[FichaJurisprudencialDetail] = Field(default_factory=list, description="Lista de fichas doctrinales asociadas.")
    link_oficial: str = Field(description="Enlace oficial al portal de jurisprudencia del TSJ.")

