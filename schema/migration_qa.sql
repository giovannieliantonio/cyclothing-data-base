-- Migración: baja lógica (soft delete) + soporte del módulo de calidad de datos.
-- NO contiene datos ni credenciales. Revisar y aplicar sobre un backup / staging.
-- PostgreSQL 14+. No se aplica automáticamente.
--
-- Columna `activo boolean NOT NULL DEFAULT true` en las entidades con CRUD + reserva.
-- Las filas existentes quedan `activo = true`. No se borra nada.
--
-- Nota: `ropa.estado` (Vendido/…) es estado de venta, independiente de `activo`.
-- Nota: `subasta.estado` (Finalizada/…) es estado de la subasta, independiente de `activo`.
-- Nota: `pedido.estado_pedido` (Completado/En proceso) es estado del pedido, independiente de `activo`.

ALTER TABLE cliente  ADD COLUMN IF NOT EXISTS activo boolean NOT NULL DEFAULT true;
ALTER TABLE ropa     ADD COLUMN IF NOT EXISTS activo boolean NOT NULL DEFAULT true;
ALTER TABLE pedido   ADD COLUMN IF NOT EXISTS activo boolean NOT NULL DEFAULT true;
ALTER TABLE subasta  ADD COLUMN IF NOT EXISTS activo boolean NOT NULL DEFAULT true;
ALTER TABLE reserva  ADD COLUMN IF NOT EXISTS activo boolean NOT NULL DEFAULT true;

-- Índices útiles (opcional)
CREATE INDEX IF NOT EXISTS idx_cliente_activo      ON cliente (activo);
CREATE INDEX IF NOT EXISTS idx_ropa_activo         ON ropa (activo);
CREATE INDEX IF NOT EXISTS idx_ropa_marca          ON ropa (id_marca);
CREATE INDEX IF NOT EXISTS idx_ropa_tipo           ON ropa (id_tipo_ropa);
CREATE INDEX IF NOT EXISTS idx_pedido_activo       ON pedido (activo);
CREATE INDEX IF NOT EXISTS idx_pedido_fecha        ON pedido (fecha_pedido);
CREATE INDEX IF NOT EXISTS idx_pedido_rut          ON pedido (rut_cliente);
CREATE INDEX IF NOT EXISTS idx_subasta_activo      ON subasta (activo);
CREATE INDEX IF NOT EXISTS idx_subasta_codigo      ON subasta (codigo_prenda);
CREATE INDEX IF NOT EXISTS idx_puja_subasta        ON puja (id_subasta);
CREATE INDEX IF NOT EXISTS idx_detalle_codigo      ON detalle_pedido (codigo_prenda);
CREATE INDEX IF NOT EXISTS idx_reserva_activo      ON reserva (activo);
