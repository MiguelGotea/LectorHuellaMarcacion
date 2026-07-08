-- ================================================================
-- Script: Agregar columna de minucias de huella dactilar
-- Tabla:  operarios (u839374897_erp)
-- ================================================================
-- Ejecutar directamente en el panel MySQL de Hostinger
-- Es idempotente: la comprobación IF NOT EXISTS evita errores
-- al correrlo más de una vez.
-- ================================================================

ALTER TABLE `Operarios`
  ADD COLUMN IF NOT EXISTS `minucias_huella` JSON NULL DEFAULT NULL
  COMMENT 'Array JSON con hasta 3 plantillas de minucias NBIS. Cada elemento: {muestra:1|2|3, xyt:"...", calidad:0-100, fecha:"YYYY-MM-DD HH:MM:SS"}';

-- Verificación (correr después del ALTER para confirmar):
-- SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_COMMENT
-- FROM INFORMATION_SCHEMA.COLUMNS
-- WHERE TABLE_SCHEMA = 'u839374897_erp'
--   AND TABLE_NAME   = 'Operarios'
--   AND COLUMN_NAME  = 'minucias_huella';
