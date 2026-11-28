# Arquitectura

```mermaid
flowchart LR
  UI[React: integrante 4] --> API[FastAPI]
  API --> FIN[Reglas, consultas y simulación]
  FIN --> DB[(Supabase PostgreSQL)]
  API --> VOICE[Voz e IA: Gemini, ElevenLabs, Firecrawl]
  API -. contrato 501 .-> VAULT[Solana Devnet: integrante 3]
```

Los endpoints validan solicitudes, los servicios contienen reglas y el repositorio accede a Supabase. La configuración centraliza umbrales y credenciales. El análisis se calcula de nuevo; las recomendaciones guardadas pueden conservar valores anteriores y estados ya decididos. El MVP trabaja en USD y supone un volumen pequeño: las consultas completas están sujetas a límites de filas de Supabase y no constituyen una solución de paginación para producción.
