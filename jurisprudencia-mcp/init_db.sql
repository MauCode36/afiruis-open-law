-- ==============================================================================
-- AFIRUIS — Open Law Bolivia: Esquema SQL Unificado e Idempotente (PostgreSQL 16 + pgvector)
-- Incluye:
--   1. Jurisprudencia multi-fuente (TSJ, TCP Bolivia, Agroambiental)
--   2. Fichas doctrinales y chunks híbridos (HNSW 1536d + BM25 español)
--   3. Árbol Jurisprudencial oficial del TSJ
--   4. Legislación boliviana con control de vigencia normativa
-- ==============================================================================

-- Habilitar extensión vectorial pgvector
CREATE EXTENSION IF NOT EXISTS vector;

-- ==============================================================================
-- 1. RESOLUCIONES JUDICIALES Y CONSTITUCIONALES (Multi-fuente)
-- ==============================================================================
CREATE TABLE IF NOT EXISTS resoluciones (
    id                      SERIAL PRIMARY KEY,
    id_origen               INT NOT NULL,
    fuente                  TEXT NOT NULL DEFAULT 'tsj',
    nro_resolucion          TEXT NOT NULL,
    tipo_resolucion         TEXT,
    fecha_emision           DATE,
    sala                    TEXT,
    materia                 TEXT,
    departamento            TEXT,
    forma_resolucion        TEXT,
    magistrado              TEXT,
    nro_expediente          TEXT,
    demandante              TEXT,
    demandado               TEXT,
    proceso                 TEXT,
    tiene_html              BOOLEAN,
    tiene_contenido         BOOLEAN,
    estructura_detectada    BOOLEAN,
    num_fichas              INT DEFAULT 0,
    md_path                 TEXT,
    created_at              TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_resoluciones_fuente_id_origen UNIQUE (fuente, id_origen)
);

CREATE INDEX IF NOT EXISTS idx_resoluciones_filtros
    ON resoluciones (materia, sala, fecha_emision, departamento);
CREATE INDEX IF NOT EXISTS idx_resoluciones_res
    ON resoluciones (nro_resolucion);
CREATE INDEX IF NOT EXISTS idx_resoluciones_id_origen
    ON resoluciones (id_origen);
CREATE INDEX IF NOT EXISTS idx_resoluciones_fuente
    ON resoluciones (fuente);
CREATE INDEX IF NOT EXISTS idx_resoluciones_fuente_materia
    ON resoluciones (fuente, materia);

-- ==============================================================================
-- 2. FICHAS DOCTRINALES / JURISPRUDENCIALES (1:N con resoluciones)
-- ==============================================================================
CREATE TABLE IF NOT EXISTS fichas_jurisprudenciales (
    id                      SERIAL PRIMARY KEY,
    resolucion_id           INT NOT NULL REFERENCES resoluciones(id) ON DELETE CASCADE,
    numero_ficha            INT NOT NULL,
    descriptor              TEXT[],
    restrictor              TEXT,
    tipo_jurisprudencia     TEXT,
    ratio_decidendi         TEXT,
    maxima                  TEXT,
    sintesis                TEXT,
    precedente              TEXT,
    metadata                JSONB
);

CREATE INDEX IF NOT EXISTS idx_fichas_resolucion_id
    ON fichas_jurisprudenciales (resolucion_id);
CREATE INDEX IF NOT EXISTS idx_fichas_descriptor
    ON fichas_jurisprudenciales USING GIN (descriptor);
CREATE INDEX IF NOT EXISTS idx_fichas_tipo
    ON fichas_jurisprudenciales (tipo_jurisprudencia);

-- ==============================================================================
-- 3. CHUNKS PARA BÚSQUEDA HÍBRIDA (Vectorial HNSW + Léxica BM25)
-- ==============================================================================
CREATE TABLE IF NOT EXISTS chunks (
    id                      SERIAL PRIMARY KEY,
    resolucion_id           INT NOT NULL REFERENCES resoluciones(id) ON DELETE CASCADE,
    ficha_id                INT REFERENCES fichas_jurisprudenciales(id) ON DELETE SET NULL,
    origen_chunk            TEXT NOT NULL,
    seccion                 TEXT NOT NULL,
    texto                   TEXT NOT NULL,
    num_tokens_est          INT,
    embedding               vector(1536),
    tsv                     tsvector GENERATED ALWAYS AS (to_tsvector('spanish', texto)) STORED
);

CREATE INDEX IF NOT EXISTS idx_chunks_resolucion
    ON chunks (resolucion_id);
CREATE INDEX IF NOT EXISTS idx_chunks_tsv
    ON chunks USING GIN (tsv);
CREATE INDEX IF NOT EXISTS idx_chunks_embedding_hnsw
    ON chunks USING hnsw (embedding vector_cosine_ops);

-- ==============================================================================
-- 4. ÁRBOL JURISPRUDENCIAL OFICIAL DEL TSJ
-- ==============================================================================
CREATE TABLE IF NOT EXISTS tsj_arbol_nodos (
    id                      INT PRIMARY KEY,
    id_padre                INT REFERENCES tsj_arbol_nodos(id) ON DELETE CASCADE,
    nombre                  TEXT NOT NULL,
    materia_raiz            TEXT NOT NULL,
    nivel                   INT NOT NULL,
    path_completo           TEXT NOT NULL,
    num_subnodos            INT DEFAULT 0,
    embedding               vector(1536),
    tsv                     tsvector GENERATED ALWAYS AS (
        to_tsvector('spanish', path_completo || ' ' || nombre)
    ) STORED
);

CREATE TABLE IF NOT EXISTS tsj_resolucion_arbol (
    id                      SERIAL PRIMARY KEY,
    nodo_id                 INT NOT NULL REFERENCES tsj_arbol_nodos(id) ON DELETE CASCADE,
    id_resolucion_origen    INT NOT NULL,
    nro_resolucion          TEXT NOT NULL,
    fecha_emision           DATE,
    sala                    TEXT,
    tipo_resolucion         TEXT,
    magistrado              TEXT,
    forma_resolucion        TEXT,
    resolucion_id           INT REFERENCES resoluciones(id) ON DELETE SET NULL,
    created_at              TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (nodo_id, id_resolucion_origen)
);

CREATE INDEX IF NOT EXISTS idx_tsj_arbol_padre
    ON tsj_arbol_nodos (id_padre);
CREATE INDEX IF NOT EXISTS idx_tsj_arbol_materia
    ON tsj_arbol_nodos (materia_raiz);
CREATE INDEX IF NOT EXISTS idx_tsj_arbol_tsv
    ON tsj_arbol_nodos USING GIN (tsv);
CREATE INDEX IF NOT EXISTS idx_tsj_arbol_embedding_hnsw
    ON tsj_arbol_nodos USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS idx_tsj_res_arbol_nodo
    ON tsj_resolucion_arbol (nodo_id);
CREATE INDEX IF NOT EXISTS idx_tsj_res_arbol_res_local
    ON tsj_resolucion_arbol (resolucion_id);
CREATE INDEX IF NOT EXISTS idx_tsj_res_arbol_nro_res
    ON tsj_resolucion_arbol (nro_resolucion);

-- ==============================================================================
-- 5. LEGISLACIÓN BOLIVIANA Y CONTROL DE VIGENCIA NORMATIVA
-- ==============================================================================
CREATE TABLE IF NOT EXISTS normas (
    id                      SERIAL PRIMARY KEY,
    id_lexivox              VARCHAR(100) UNIQUE NOT NULL,
    codigo                  VARCHAR(50) NOT NULL,
    titulo                  VARCHAR(500) NOT NULL,
    tipo                    VARCHAR(50),
    materia                 VARCHAR(50),
    fecha_promulgacion      VARCHAR(50),
    url_oficial             TEXT,
    total_articulos         INT DEFAULT 0,
    dcmi_metadata           JSONB,
    relaciones_normativas   JSONB,
    created_at              TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS normas_articulos (
    id                      SERIAL PRIMARY KEY,
    norma_id                INT REFERENCES normas(id) ON DELETE CASCADE,
    codigo_norma            VARCHAR(50) NOT NULL,
    numero_articulo         VARCHAR(50) NOT NULL,
    titulo_articulo         VARCHAR(500),
    jerarquia_texto         VARCHAR(500),
    contenido_texto         TEXT NOT NULL,
    estado_vigencia         VARCHAR(30) DEFAULT 'VIGENTE',
    modificado_por          VARCHAR(255),
    nota_vigencia           TEXT,
    texto_historico         JSONB,
    tsv                     tsvector GENERATED ALWAYS AS (
        to_tsvector(
            'spanish',
            coalesce(codigo_norma, '') || ' ' ||
            coalesce(titulo_articulo, '') || ' ' ||
            coalesce(jerarquia_texto, '') || ' ' ||
            coalesce(modificado_por, '') || ' ' ||
            coalesce(nota_vigencia, '') || ' ' ||
            coalesce(contenido_texto, '')
        )
    ) STORED,
    embedding               vector(1536),
    created_at              TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_normas_codigo
    ON normas (codigo);
CREATE INDEX IF NOT EXISTS idx_normas_materia
    ON normas (materia);
CREATE INDEX IF NOT EXISTS idx_normas_articulos_tsv
    ON normas_articulos USING GIN (tsv);
CREATE INDEX IF NOT EXISTS idx_normas_articulos_norma_num
    ON normas_articulos (codigo_norma, numero_articulo);
CREATE INDEX IF NOT EXISTS idx_normas_articulos_embedding_hnsw
    ON normas_articulos USING hnsw (embedding vector_cosine_ops);
