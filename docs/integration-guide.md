# Integración del equipo

## IA y voz

`FinOpsEngine.analyze`, `FinOpsQueries` y `FinOpsSimulation.simulate` aceptan repositorios inyectables; usan los modelos de `app.schemas.finops`. El servicio de voz puede consumir la API o estos servicios en backend. Implementar proveedores en `app/services/ai` y conectar `voice/command` respetando `app.schemas.voice`. Devolver intención, mensaje, datos, URL de audio y `requires_confirmation`. La interpretación de voz nunca autoriza una operación financiera: confirmación y autorización deben verificarse por separado. Firecrawl debe consultar solo fuentes públicas.

## Blockchain

Consultar departamentos y recomendaciones mediante API; vincular transacciones por `department_id` y `recommendation_id` opcional. `vault_transactions` contiene acción, importe, cuentas, clave de idempotencia, firma, URL, estado y fechas. Completar los cuatro endpoints y sus contratos, validando identidad, autorización, confirmación explícita, saldo, mint, red, precisión, límites y propiedad de cuentas. La idempotencia debe persistir antes del envío y resolver reintentos y resultados inciertos sin repetir transferencias. Definir y documentar la cuenta fuente, destino y autoridad; actualmente no están decididas. No suponer saldo ni firma. El valor `confirmed` del cliente no es autorización.

## Frontend

Consumir `/api/v1` en el origen configurado; ver [contratos](api-contracts.md) y OpenAPI. Los importes son cadenas: usar aritmética decimal o mostrarlos sin convertirlos a números binarios. Manejar 400, 422, 501 y fallos de red. Configurar `CORS_ORIGINS` en el backend con el origen exacto de Vercel. Los contratos de voz/Vault son 501; no mostrar éxito simulado.

```js
const response = await fetch(`${API_BASE}/simulate`, {
  method: 'POST', headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({year: 2026, month: 11, projection_months: 12})
});
if (!response.ok) throw new Error(`API: ${response.status}`);
const simulation = await response.json();
console.log(simulation.estimated_monthly_savings); // string
```
