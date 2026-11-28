# Contratos HTTP

Base local: `http://localhost:8000/api/v1`. Swagger y `/openapi.json` son la referencia de esquemas; Decimal se serializa como cadena JSON. Las lecturas usan noviembre 2026 por defecto y aceptan `year` y `month` (2000–2100, 1–12).

| Método y ruta | Estado y parámetros |
|---|---|
| GET /dashboard | Análisis calculado de solo lectura |
| GET /costs | `provider`, `department_id` |
| GET /departments | Presupuestos y gasto |
| GET /recommendations | `department_id`, `recommendation_type`, `severity`, `status`; registros persistidos |
| POST /simulate | JSON con `year`, `month`, `department_id`, `recommendation_ids`, `recommendation_types`, `projection_months` (1–36) |
| POST /analyze | `year`, `month`; requiere cabecera `X-Admin-Key`, devuelve resumen y registros persistidos |
| POST /voice/command | Interpreta voz con Gemini y responde con contexto FinOps; acciones sensibles requieren confirmación |
| POST /voice/synthesize | Sintetiza texto con ElevenLabs y devuelve audio Base64 |
| POST /pricing/oracle | Busca y extrae precios públicos con Firecrawl |
| GET /vault/balance, /vault/transactions | Contratos provisionales, 501 |
| POST /vault/transfer, /vault/freeze | Contratos provisionales, 501 |

Los filtros de lectura se combinan con año y mes. Los UUID y enums inválidos devuelven 422; selección inválida de simulación devuelve 400. Los proveedores externos devuelven 503 si no tienen claves y 502 si fallan. El análisis devuelve 503 si la clave administrativa no está configurada y 403 si es incorrecta. La simulación solo considera recomendaciones pendientes o aprobadas de cómputo y discos, y no cambia datos. Si existen varias recomendaciones para el mismo costo o un ahorro supera ese costo, rechaza la simulación.

```bash
curl 'http://localhost:8000/api/v1/dashboard?year=2026&month=11'
curl -X POST 'http://localhost:8000/api/v1/analyze?year=2026&month=11' -H "X-Admin-Key: $ADMIN_API_KEY"
curl -X POST 'http://localhost:8000/api/v1/simulate' -H 'Content-Type: application/json' -d '{"year":2026,"month":11,"recommendation_types":["underutilized_compute"],"projection_months":12}'
```

Los contratos provisionales de transferencia y congelamiento exigen `idempotency_key` con formato UUID; antes aceptaban cadenas arbitrarias. Las solicitudes válidas siguen devolviendo 501 hasta que se implemente Vault. Errores conocidos de conectividad o acceso a datos devuelven 503 sin detalles internos.

No introducir la clave administrativa en un frontend público, ni activar operaciones financieras por el campo `confirmed`: se requiere autorización independiente.
