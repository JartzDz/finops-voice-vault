# Integración del equipo

## IA y voz

`FinOpsEngine.analyze`, `FinOpsQueries` y `FinOpsSimulation.simulate` aceptan repositorios inyectables; usan los modelos de `app.schemas.finops`. Los proveedores de Gemini, ElevenLabs y Firecrawl están en `app/services/ai` y conectados a `voice/command`, `voice/synthesize` y `pricing/oracle`. La interpretación de voz nunca autoriza una operación financiera: confirmación y autorización deben verificarse por separado. Firecrawl consulta únicamente fuentes públicas. Configure las claves en variables de entorno según `backend/.env.example`.

## Blockchain

1. Aplique la [migración incremental de Vault](../supabase/migrations/202611280001_vault_idempotency.sql) en Supabase. Para una base vacía, primero aplique la migración inicial.
2. Desde `backend/`, instale `requirements.txt` y configure las variables de `.env.example`. Wallet 1 requiere SOL de Devnet y su keypair en Base58 o como arreglo JSON de Solana CLI. Wallet 2 solo requiere su clave pública. El backend verifica el hash génesis del RPC.
3. Desde `backend/`, ejecute `python -m scripts.setup_devnet_usdc`. El script crea en una sola transacción el mint SPL USDC-Test de seis decimales, sus metadatos y las dos cuentas asociadas, y acuña 500 USDC-Test en Wallet 1. Guarde el valor impreso de `SOLANA_USDC_MINT` en `.env`. Una segunda ejecución recupera el mint existente.

Wallet 1 firma y paga las comisiones. Para todos los departamentos, la fuente y el destino son las cuentas SPL asociadas de Wallet 1 y de Wallet 2, respectivamente, para `SOLANA_USDC_MINT`. `department_id` y el `recommendation_id` opcional vinculan el registro con FinOps. La dirección de destino se configura en el servidor.

Wallet 1 también es la autoridad SPL de congelamiento del mint. El Kill-Switch congela las dos cuentas asociadas de USDC-Test, bloqueando transferencias y quema de esos tokens. `freeze: false` reactiva sus operaciones. El alcance se limita a esas dos cuentas SPL. `department_id` y `reason` quedan en la auditoría de Supabase.

Genere un UUID por operación y conserve el payload para reintentos. Supabase reserva la clave de forma única junto con el payload y los bytes de la transacción firmada antes del envío. El servidor consulta el estado de esa firma y solo puede reenviar esos mismos bytes. Si el blockhash vence sin registro, verifique la firma y el saldo antes de iniciar otra operación con un UUID nuevo. [Confirmación y expiración en Solana](https://solana.com/developers/docs/core/transactions/confirmation)

## Frontend

Consuma `/api/v1` en el origen configurado. Los importes son cadenas y se pueden mostrar directamente o procesar con aritmética decimal. Maneje 202, 400, 403, 409, 422, 502, 503 y los fallos de red. Configure `CORS_ORIGINS` en el backend con el origen exacto de Vercel. La interfaz debe consultar las operaciones de Vault mediante un servicio de confianza que mantenga privada la clave administrativa. [Contratos HTTP](api-contracts.md)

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
- **Voz:** `POST /voice/command` recibe `text`, `language`, `year`, `month` y opcionalmente `synthesize_audio`. Usa el resumen, los departamentos, los registros de costos y las recomendaciones del período como contexto de Gemini; la síntesis opcional devuelve Base64. `POST /voice/synthesize` acepta texto directo. Una intención sensible marca `requires_confirmation` y requiere un mecanismo de autorización independiente.

Solicitud de transferencia con cabecera `X-Admin-Key`.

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
