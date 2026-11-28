# Contratos HTTP

La base local es `http://localhost:8000/api/v1`. Swagger y `/openapi.json` describen los esquemas. Los decimales se serializan como cadenas JSON. Las lecturas de FinOps usan noviembre de 2026 por defecto y aceptan `year` y `month` (2000–2100, 1–12).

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
| GET /vault/balance | Saldos y estado SPL de Wallet 1 y Wallet 2 en Devnet |
| GET /vault/transactions | Historial de Supabase, con `department_id` opcional, `limit` (1–100, por defecto 50) y `offset` (por defecto 0) |
| POST /vault/transfer | Transfiere USDC-Test de Wallet 1 a Wallet 2 |
| POST /vault/freeze | `freeze: true` congela las cuentas SPL y `freeze: false` las descongela |

Los filtros de lectura de FinOps se combinan con año y mes. Los UUID y enums inválidos devuelven 422. Una selección inválida de simulación devuelve 400. Los proveedores externos devuelven 503 si no tienen claves y 502 si fallan. El análisis devuelve 503 si la clave administrativa no está configurada y 403 si es incorrecta. La simulación solo considera recomendaciones pendientes o aprobadas de cómputo y discos, y no cambia datos. Si existen varias recomendaciones para el mismo costo o un ahorro supera ese costo, rechaza la simulación.

```bash
curl 'http://localhost:8000/api/v1/dashboard?year=2026&month=11'
curl -X POST 'http://localhost:8000/api/v1/analyze?year=2026&month=11' -H "X-Admin-Key: $ADMIN_API_KEY"
curl -X POST 'http://localhost:8000/api/v1/simulate' -H 'Content-Type: application/json' -d '{"year":2026,"month":11,"recommendation_types":["underutilized_compute"],"projection_months":12}'
```

## Vault

Las cuatro rutas requieren `X-Admin-Key`. El frontend las consume a través de un servicio de confianza que autentica al usuario y agrega la cabecera en el servidor. Configure ahí la URL del backend y la clave administrativa.

| Ruta | Respuesta | Entrada |
|---|---|---|
| `GET /vault/balance` | `200` con `VaultBalance`. Los campos de Wallet 1 van en la raíz y los de Wallet 2 en `savings`. Cada wallet incluye `wallet_address`, `sol_balance`, `balance` (USDC-Test) y `frozen` (estado SPL finalizado). La raíz incluye `token_mint`, `token_symbol` y `network: "devnet"`. | Sin cuerpo ni filtros. |
| `GET /vault/transactions` | `200` con un arreglo de `VaultTransaction`, más recientes primero. Devuelve `[]` cuando no hay registros y concilia los estados finalizados disponibles en Solana. | `department_id` opcional, `limit` de 1 a 100 (50 por defecto), `offset` desde 0 (0 por defecto). |
| `POST /vault/transfer` | `202` con `status: "pending"` o `200` con el resultado terminal. Devuelve un `VaultTransaction` con firma y enlace de Explorer. | `department_id`, `idempotency_key`, `confirmed: true` y `amount` positivo como cadena decimal de hasta seis decimales. Admite `recommendation_id`. |
| `POST /vault/freeze` | `202` con `status: "pending"` o `200` con el resultado terminal. Devuelve un `VaultTransaction`. Una vez finalizado, `frozen` indica el estado resultante de las dos cuentas SPL. | `department_id`, `idempotency_key`, `confirmed: true`, `freeze` (booleano) y `reason` de 1 a 1000 caracteres con al menos un carácter distinto de espacio. Admite `recommendation_id`. |

Ejemplo de `VaultBalance`. Las direcciones y los saldos ilustran el formato.

```json
{
  "wallet_address": "WALLET_1",
  "sol_balance": "1.982217520",
  "balance": "500.000000",
  "frozen": false,
  "token_mint": "MINT_USDC_TEST",
  "token_symbol": "USDC-Test",
  "network": "devnet",
  "savings": {
    "wallet_address": "WALLET_2",
    "sol_balance": "0.000000000",
    "balance": "0.000000",
    "frozen": false
  }
}
```

Ejemplo de `VaultTransaction` confirmado. La firma se expone en `solana_tx` y `tx_signature`. Use `explorer_url` para enlazar directamente a la transacción en Devnet.

```json
{
  "id": "00000000-0000-4000-8000-000000000002",
  "department_id": "00000000-0000-4000-8000-000000000001",
  "recommendation_id": null,
  "action": "transfer",
  "amount": "0.000001",
  "status": "confirmed",
  "solana_tx": "FIRMA_SOLANA",
  "tx_signature": "FIRMA_SOLANA",
  "explorer_url": "https://explorer.solana.com/tx/FIRMA_SOLANA?cluster=devnet",
  "created_at": "2026-11-28T18:00:00Z",
  "confirmed_at": "2026-11-28T18:00:15Z",
  "error_message": null,
  "frozen": null
}
```

Los POST devuelven la firma asignada desde `202`. Muestre la operación como pendiente mientras `status` sea `pending`. Al llegar a un estado terminal, muestre el éxito si `status` es `confirmed` o el `error_message` si es `failed`. Para `action: "freeze"` o `"unfreeze"`, `frozen` vale `true` o `false` solo tras la confirmación, respectivamente. Los saldos y los importes se devuelven como cadenas decimales. Las filas históricas pueden tener `solana_tx`, `tx_signature` y `explorer_url` nulos.

Use UUID para `department_id`, `idempotency_key` y el `recommendation_id` opcional cuando se proporcione. La recomendación debe pertenecer al departamento. Ante un `202` o una respuesta incierta, consulte el historial del departamento o reintente el mismo POST con el mismo UUID y payload. Use un UUID nuevo para una operación nueva, como descongelar después de congelar.

| HTTP | Cuándo se devuelve |
|---|---|
| `403` | Falta `X-Admin-Key` o es incorrecta. |
| `409` | El UUID ya está reservado para otro payload, los fondos son insuficientes, alguna cuenta impide la transferencia por estar congelada o ambas cuentas ya tienen el estado de congelamiento solicitado. |
| `422` | Entrada inválida, `confirmed` distinto de `true`, departamento inexistente o recomendación ajena al departamento. |
| `502` | Falló la lectura de saldos de Solana o el RPC falló antes de reservar una operación nueva. |
| `503` | Falta configuración administrativa o de Vault, o Supabase no está disponible para la operación. |
