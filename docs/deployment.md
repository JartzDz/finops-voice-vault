# Despliegue

Render es una opción sencilla para un único servicio Docker y Supabase externo. Crear un Web Service conectado al repositorio y rama deseada, elegir Docker, raíz `backend`, Dockerfile `Dockerfile` y health check `/health`. Render construye con el Dockerfile y proporciona `PORT`; el comando de imagen escucha en `0.0.0.0` sin reload. Configurar `APP_ENV=production`, `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `ADMIN_API_KEY` y `CORS_ORIGINS` como JSON con el origen exacto del frontend, más umbrales opcionales de `.env.example`. No poner secretos en Git, imagen o frontend.

Tras desplegar, consultar `/health`, `/docs` y `/api/v1/dashboard`; comprobar CORS y que `/analyze` rechace peticiones sin clave. `/health` comprueba solo que el proceso responde, no la disponibilidad de Supabase. El servicio no incluye autorización para lecturas privadas; protegerlas antes de publicar información sensible. No se ha desplegado ni verificado ninguna URL pública.
