# FinOps Voice Vault

MVP de análisis financiero multicloud para Dev3pack. Usa datos sintéticos de AWS y Azure inspirados en FOCUS, no una implementación certificada del estándar. Las recomendaciones son estimaciones; no son dinero recuperado ni fondos del Vault. USDC-Test no es USDC real.

FastAPI coordina consultas, reglas financieras, persistencia en PostgreSQL/Supabase y simulación de solo lectura. Las integraciones de voz y Solana tienen contratos provisionales y devuelven 501. El frontend React y esas integraciones corresponden a otros integrantes. Véanse [arquitectura](docs/architecture.md), [base de datos](docs/database.md), [contratos](docs/api-contracts.md), [integración](docs/integration-guide.md), [despliegue](docs/deployment.md) y [demo](docs/demo-guide.md).

## Inicio local

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Configurar URL y clave secreta de Supabase, y ADMIN_API_KEY para análisis persistente.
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

El backend usa la clave privilegiada de Supabase y omite RLS: no debe llegar al navegador. CORS no autentica. La clave administrativa solo autoriza servicios de confianza, no usuarios finales. Los endpoints financieros de lectura no tienen autenticación; antes de exponer datos privados se requiere autorización real. No hay transferencias reales ni despliegue verificado.
