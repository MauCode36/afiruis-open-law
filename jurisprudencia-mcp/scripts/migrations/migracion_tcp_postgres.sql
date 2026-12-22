-- Migración para soporte multi-fuente (TSJ, TCP Bolivia, Agroambiental)
-- Modifica la restricción UNIQUE de id_origen para que sea compuesta con fuente.

ALTER TABLE resoluciones DROP CONSTRAINT IF EXISTS resoluciones_id_origen_key;
ALTER TABLE resoluciones DROP CONSTRAINT IF EXISTS uq_resoluciones_fuente_id_origen;

ALTER TABLE resoluciones ADD CONSTRAINT uq_resoluciones_fuente_id_origen UNIQUE (fuente, id_origen);

CREATE INDEX IF NOT EXISTS idx_resoluciones_fuente ON resoluciones (fuente);
CREATE INDEX IF NOT EXISTS idx_resoluciones_fuente_materia ON resoluciones (fuente, materia);
