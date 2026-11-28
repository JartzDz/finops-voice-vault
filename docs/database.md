# Base de datos

Para una instalación nueva, revisar y aplicar `supabase/migrations/202611270001_initial.sql` en un proyecto Supabase vacío, por SQL Editor o CLI. Crea tablas, índices, RLS sin políticas públicas y cuatro departamentos. La clave de servicio del backend omite RLS: manténgala privada.

Para una base existente, **no aplicar el script de instalación nueva directamente**. Inspeccionar esquema, claves foráneas, políticas, datos, restricciones únicas e índices en PostgreSQL. En particular debe existir una restricción única sobre `recommendations.deduplication_key`, y ninguna restricción antigua debe impedir alertas de distintos meses. Revisar duplicados y nulos y crear una migración incremental específica tras respaldo y revisión. No se ha inspeccionado ni modificado la instancia existente; su compatibilidad no está verificada.

La clave actual usa mes UTC, UUID de departamento, tipo y UUID de `cost_usage_id` (o `department` para presupuestos). El upsert ignora duplicados, conservando UUID, estado y valores anteriores: no recalcula recomendaciones persistidas. El análisis solo lectura no escribe. El seed hace upsert por UUID determinista y puede actualizar esos registros; no elimina otros datos. Solo se agregan costos en USD.
