# Integración del equipo

## IA y voz

`FinOpsEngine.analyze`, `FinOpsQueries` y `FinOpsSimulation.simulate` aceptan repositorios inyectables; usan los modelos de `app.schemas.finops`. Los proveedores de Gemini, ElevenLabs y Firecrawl están en `app/services/ai` y conectados a `voice/command`, `voice/synthesize` y `pricing/oracle`. La interpretación de voz nunca autoriza una operación financiera: confirmación y autorización deben verificarse por separado. Firecrawl consulta únicamente fuentes públicas. Configure las claves en variables de entorno según `backend/.env.example`.

## Blockchain

Consultar departamentos y recomendaciones mediante API; vincular transacciones por `department_id` y `recommendation_id` opcional. `vault_transactions` contiene acción, importe, cuentas, clave de idempotencia, firma, URL, estado y fechas. Completar los cuatro endpoints y sus contratos, validando identidad, autorización, confirmación explícita, saldo, mint, red, precisión, límites y propiedad de cuentas. La clave `idempotency_key` es un UUID generado por el cliente una sola vez por operación y reutilizado en cada reintento; su unicidad debe imponerse en la base. Reutilizar la clave con un contenido distinto debe producir un conflicto controlado. La idempotencia debe persistir antes del envío y resolver reintentos y resultados inciertos sin repetir transferencias. Definir y documentar la cuenta fuente, destino y autoridad; actualmente no están decididas. No suponer saldo ni firma. El valor `confirmed` del cliente no es autorización.

## Frontend

Consumir `/api/v1` en el origen configurado; ver [contratos](api-contracts.md) y OpenAPI. Los importes son cadenas: usar aritmética decimal o mostrarlos sin convertirlos a números binarios. Manejar 400, 422, 502, 503, 501 y fallos de red. Configurar `CORS_ORIGINS` en el backend con el origen exacto de Vercel. Solo las rutas de Vault siguen provisionales con 501; no mostrar éxito simulado para intenciones de voz.

```js
const response = await fetch(`${API_BASE}/simulate`, {
  method: 'POST', headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({year: 2026, month: 11, projection_months: 12})
});
if (!response.ok) throw new Error(`API: ${response.status}`);
const simulation = await response.json();
console.log(simulation.estimated_monthly_savings); // string
```

## Contrato de trabajo para la integración

- **Datos y FinOps:** consultar y simular mediante los servicios o rutas existentes. Los UUID de recomendaciones se obtienen de `/recommendations` después de persistir el análisis; el resultado calculado de `/dashboard` no cambia sus estados.
- **Voz:** `POST /voice/command` recibe `text`, `language`, `year`, `month` y opcionalmente `synthesize_audio`. Usa el contexto del motor FinOps y Gemini; la síntesis opcional devuelve Base64. `POST /voice/synthesize` acepta texto directo. Una intención sensible marca `requires_confirmation` y requiere un mecanismo de autorización independiente.
- **Vault:** la fuente prevista de una transferencia es la cuenta de tokens controlada por el Vault; el backend de blockchain resolverá el destino autorizado del departamento mediante una configuración o asociación confiable. El cliente no elige arbitrariamente una cuenta ni recibe claves privadas. La representación de esas asociaciones y la autoridad/firma son decisiones de implementación de blockchain y deben documentarse antes de habilitar operaciones. No se presupone una dirección ni saldo.
- **Transferencia:** `department_id` y `idempotency_key` son UUID; `recommendation_id` es opcional y `amount` es un decimal positivo expresado como cadena. La clave se genera una vez por intención y se conserva durante los reintentos. `confirmed` registra la intención, pero no constituye autorización.
- **Congelamiento:** `department_id`, `freeze`, `reason`, `idempotency_key` y `confirmed` forman la solicitud. El equipo blockchain debe definir explícitamente el alcance real del congelamiento y las autoridades SPL antes de implementarlo.
- **Errores:** 422 indica entrada inválida, 400 selección de simulación inválida, 502 proveedor externo no disponible, 503 credenciales o servicios necesarios no configurados y 501 integración Vault aún no implementada. Ninguna intención de voz representa una operación ejecutada.

Ejemplo de contrato de transferencia (actualmente devuelve 501):

```json
{
  "department_id": "00000000-0000-4000-8000-000000000001",
  "recommendation_id": null,
  "amount": "25.00",
  "idempotency_key": "00000000-0000-4000-8000-000000000002",
  "confirmed": true
}
```

Los UUID del ejemplo son ilustrativos; el cliente debe usar identificadores reales y una clave única por operación. Ningún ahorro estimado crea tokens ni autoriza una transferencia.
