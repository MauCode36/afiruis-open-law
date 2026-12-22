-- Migración para soporte de Árbol Jurisprudencial TSJ en AFIRUIS

CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Tabla jerárquica de nodos temáticos del Árbol Jurisprudencial TSJ
CREATE TABLE IF NOT EXISTS tsj_arbol_nodos (
    id                      INT PRIMARY KEY,
    id_padre                INT REFERENCES tsj_arbol_nodos(id) ON DELETE CASCADE,
    nombre                  TEXT NOT NULL,
    materia_raiz            TEXT NOT NULL,
    nivel                   INT NOT NULL,
    path_completo           TEXT NOT NULL,
    num_subnodos            INT DEFAULT 0,
    embedding               vector(1536),
    tsv                     tsvector GENERATED ALWAYS AS (to_tsvector('spanish', path_completo || ' ' || nombre)) STORED
);

-- 2. Tabla de relación de resoluciones vinculadas a nodos temáticos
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

-- Índices para consultas de alto rendimiento
CREATE INDEX IF NOT EXISTS idx_tsj_arbol_padre ON tsj_arbol_nodos(id_padre);
CREATE INDEX IF NOT EXISTS idx_tsj_arbol_materia ON tsj_arbol_nodos(materia_raiz);
CREATE INDEX IF NOT EXISTS idx_tsj_arbol_tsv ON tsj_arbol_nodos USING GIN(tsv);
CREATE INDEX IF NOT EXISTS idx_tsj_res_arbol_nodo ON tsj_resolucion_arbol(nodo_id);
CREATE INDEX IF NOT EXISTS idx_tsj_res_arbol_res_local ON tsj_resolucion_arbol(resolucion_id);
CREATE INDEX IF NOT EXISTS idx_tsj_res_arbol_nro_res ON tsj_resolucion_arbol(nro_resolucion);
