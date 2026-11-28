# FinOps Voice Vault

MVP de análisis financiero multicloud para Dev3pack. Usa datos sintéticos de AWS y Azure inspirados en FOCUS, no una implementación certificada del estándar. Las recomendaciones son estimaciones; no son dinero recuperado ni fondos del Vault. USDC-Test no es USDC real.

FastAPI coordina consultas, reglas financieras, persistencia en PostgreSQL/Supabase y simulación de solo lectura. Gemini interpreta comandos usando el análisis FinOps; ElevenLabs sintetiza audio Base64; Firecrawl busca y extrae tarifas públicas. La integración con Solana sigue pendiente. Véanse [arquitectura](docs/architecture.md), [base de datos](docs/database.md), [contratos](docs/api-contracts.md), [integración](docs/integration-guide.md), [despliegue](docs/deployment.md) y [demo](docs/demo-guide.md).

## Inicio local

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Configurar Supabase. Para las integraciones del turno 2, añadir las claves indicadas en backend/.env.example.
python -m scripts.check_connection
python -m scripts.seed_data
python -m scripts.run_finops
python -m scripts.save_recommendations
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

La migración para una instalación nueva y las precauciones para una base existente están en [base de datos](docs/database.md). No ejecutar el seed en datos ajenos sin revisar los identificadores deterministas: hace upsert de esos registros. El script de persistencia requiere el índice único indicado y conserva los valores y estados existentes.

Swagger: http://localhost:8000/docs; OpenAPI: http://localhost:8000/openapi.json. Ejecutar pruebas offline con `cd backend && python -m pytest -q`. El archivo `backend/requirements.txt` conserva las versiones fijadas existentes e incluye herramientas de prueba.

Docker: `docker build -t finops-backend backend` y `docker run --env-file backend/.env -p 8000:8000 finops-backend`. No copiar `.env` a la imagen. Para Render y sus variables, consulte la guía de despliegue.

## Responsabilidades

1. Backend, datos, reglas, API, pruebas e infraestructura.
2. Gemini, ElevenLabs, Firecrawl e interpretación de voz.
3. Solana Devnet, token de prueba, Vault, autorización e idempotencia efectiva.
4. React/Vite, dashboard, voz de navegador y despliegue frontend.

### Integraciones del turno 2

Configura `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`, `FIRECRAWL_API_KEY` y `GEMINI_API_KEY` en `backend/.env`. `GEMINI_MODEL` y `ELEVENLABS_MODEL_ID` tienen valores predeterminados. Mantén estas claves solo en el backend y nunca las publiques en el frontend.

- `POST /api/v1/voice/synthesize` convierte texto a MP3 y devuelve `audio_base64` y `audio_mime_type`.
- `POST /api/v1/voice/command` interpreta la solicitud con Gemini y usa el análisis FinOps del periodo pedido como contexto. `synthesize_audio: true` también devuelve audio Base64.
- `POST /api/v1/pricing/oracle` busca precios públicos y devuelve tarifas extraídas, fuentes y hora de consulta.

La clasificación de `apply_savings`, `increase_limit`, `transfer` y `freeze` solo indica que hace falta confirmación. Este endpoint no ejecuta acciones financieras ni transacciones de Solana.

El backend usa la clave privilegiada de Supabase y omite RLS: no debe llegar al navegador. CORS no autentica. La clave administrativa solo autoriza servicios de confianza, no usuarios finales. Los endpoints financieros de lectura no tienen autenticación; antes de exponer datos privados se requiere autorización real. No hay transferencias reales ni despliegue verificado.
