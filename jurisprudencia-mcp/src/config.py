"""
Módulo de Configuración y Fábrica de Modelos (Model Factory).
Permite desacoplar los agentes de un proveedor específico de LLM.
Soporta OpenAI, DeepSeek, modelos locales (Ollama/vLLM/LM Studio) y Anthropic
a través de la configuración en .env.
"""

import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

# Cargar .env desde la raíz del proyecto
ROOT_DIR = Path(__file__).resolve().parent.parent
env_path = ROOT_DIR / ".env"
if env_path.exists():
    load_dotenv(env_path)

# Variables de Base de Datos
DB_URI = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5434/jurisprudencia_db")

# Variables de LLM
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai").lower()
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.0"))
LLM_BASE_URL = os.getenv("LLM_BASE_URL", None)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
# Nivel de esfuerzo para modelos Claude (low | medium | high | xhigh | max)
LLM_EFFORT = os.getenv("LLM_EFFORT", "medium").lower()
LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "16000"))

# Variables de Embeddings
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "1536"))

# Orígenes permitidos para CORS
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000").split(",")
    if o.strip()
]

def _get_node_env(key_prefix: str, node_name: str) -> Optional[str]:
    """Busca variables de entorno por nombre de nodo exacto o alias simplificado."""
    if not node_name:
        return None
    raw_name = node_name.upper().strip()
    # 1. Búsqueda exacta: ej. LLM_MODEL_CONTEXT_NODE
    val = os.getenv(f"{key_prefix}_{raw_name}")
    if val:
        return val
    # 2. Búsqueda sin sufijo _NODE: ej. LLM_MODEL_CONTEXT
    if raw_name.endswith("_NODE"):
        short_name = raw_name[:-5]
        val = os.getenv(f"{key_prefix}_{short_name}")
        if val:
            return val
    # 3. Búsqueda sin sufijo _JURISPRUDENCIA o similar
    if "ESTRUCTURACION" in raw_name:
        val = os.getenv(f"{key_prefix}_ESTRUCTURACION")
        if val:
            return val
    return None

def get_llm(
    temperature: Optional[float] = None,
    model: Optional[str] = None,
    node_name: Optional[str] = None,
    base_url: Optional[str] = None,
    api_key: Optional[str] = None
):
    """
    Fábrica de Modelos: Instancia y retorna el modelo de chat configurado.
    Soporta OpenAI y cualquier endpoint compatible (DeepSeek, Groq, vLLM, Ollama, LM Studio).
    
    Jerarquía de resolución del modelo:
    1. Parámetro explícito `model`
    2. Variable de entorno específica del nodo (ej. LLM_MODEL_SINTESIS, LLM_MODEL_ROUTER, etc.)
    3. Variable de entorno global `LLM_MODEL` (por defecto: 'gpt-4o-mini')
    """
    # 1. Determinar el modelo
    if model:
        mdl = model
    elif node_name:
        node_mdl = _get_node_env("LLM_MODEL", node_name)
        mdl = node_mdl if node_mdl else LLM_MODEL
    else:
        mdl = LLM_MODEL

    # 2. Determinar la temperatura
    if temperature is not None:
        temp = temperature
    elif node_name:
        node_temp = _get_node_env("LLM_TEMP", node_name) or _get_node_env("LLM_TEMPERATURE", node_name)
        temp = float(node_temp) if node_temp is not None else LLM_TEMPERATURE
    else:
        temp = LLM_TEMPERATURE

    # 3. Rama Anthropic (Claude): se detecta por proveedor o por el nombre del modelo
    if mdl.lower().startswith("claude"):
        from langchain_anthropic import ChatAnthropic

        effort = (_get_node_env("LLM_EFFORT", node_name) if node_name else None) or LLM_EFFORT
        # Los modelos Claude actuales rechazan `temperature` y el tool_choice forzado:
        # la temperatura se ignora y la profundidad se controla con `effort`.
        return ChatAnthropic(
            model=mdl,
            api_key=api_key or ANTHROPIC_API_KEY,
            max_tokens=LLM_MAX_TOKENS,
            output_config={"effort": effort},
        )

    # 4. Determinar Base URL y API Key
    resolved_base_url = (
        base_url or
        (_get_node_env("LLM_BASE_URL", node_name) if node_name else None) or
        LLM_BASE_URL
    )

    resolved_api_key = (
        api_key or
        (_get_node_env("OPENAI_API_KEY", node_name) if node_name else None) or
        OPENAI_API_KEY
    )

    from langchain_openai import ChatOpenAI

    # Parámetros para ChatOpenAI
    kwargs = {
        "model": mdl,
        "temperature": temp,
        "api_key": resolved_api_key
    }

    # En modelos que soportan reasoning_effort (como gpt-5.6-luna / o-series), fijar 'none' para tool calling
    if any(k in mdl.lower() for k in ["luna", "o1", "o3", "gpt-5"]):
        kwargs["reasoning_effort"] = "none"

    if resolved_base_url:
        kwargs["base_url"] = resolved_base_url

    return ChatOpenAI(**kwargs)

def get_structured_llm(llm, schema):
    """
    Envuelve un LLM para que devuelva una instancia validada del esquema Pydantic `schema`.

    Claude (Sonnet/Opus 5.5) rechaza el tool_choice forzado que usa `function_calling`,
    por lo que en Anthropic se usa `json_schema` (structured outputs nativos). En OpenAI
    y compatibles se mantiene `function_calling`, que tolera campos opcionales.

    Args:
        llm: Instancia devuelta por `get_llm(...)`.
        schema: Clase Pydantic que describe la salida esperada.

    Returns:
        Runnable que produce objetos `schema`.
    """
    method = "json_schema" if type(llm).__name__ == "ChatAnthropic" else "function_calling"
    return llm.with_structured_output(schema, method=method)

def get_embeddings():
    """Retorna la instancia del modelo de embeddings para consultas."""
    from langchain_openai import OpenAIEmbeddings

    return OpenAIEmbeddings(
        model=EMBEDDING_MODEL,
        openai_api_key=OPENAI_API_KEY
    )
