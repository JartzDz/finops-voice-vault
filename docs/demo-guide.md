# Demostración

Preparar una base de prueba con la migración de instalación nueva, configurar `backend/.env`, ejecutar `python -m scripts.seed_data` y `python -m scripts.save_recommendations` desde `backend`, e iniciar Uvicorn. A continuación:

```bash
curl -s 'http://localhost:8000/api/v1/dashboard?year=2026&month=11'
curl -s 'http://localhost:8000/api/v1/recommendations?year=2026&month=11'
curl -s 'http://localhost:8000/api/v1/departments?year=2026&month=11'
curl -s -X POST 'http://localhost:8000/api/v1/simulate' -H 'Content-Type: application/json' -d '{"year":2026,"month":11,"recommendation_types":["underutilized_compute"],"projection_months":12}'
curl -i 'http://localhost:8000/api/v1/vault/balance'
curl -i -X POST 'http://localhost:8000/api/v1/voice/command' -H 'Content-Type: application/json' -d '{"text":"Mostrar dashboard"}'
```

Referencia del dataset: 17 recomendaciones, ahorro estimado mensual 1756.72 USD y anual 21080.64 USD. Engineering: gasto 3123.37, presupuesto 1500, ahorro de cómputo 1261.95 y gasto proyectado 1861.42 USD; sigue excedido. La simulación requiere recomendaciones persistidas. Voz necesita claves de Supabase y Gemini; síntesis y precios requieren además las claves de ElevenLabs y Firecrawl. La demostración de Vault usa el mint de Devnet y la clave administrativa. [Configuración de Vault](integration-guide.md#blockchain)
