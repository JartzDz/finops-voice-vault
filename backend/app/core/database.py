from functools import lru_cache

from supabase import Client, create_client

from app.core.config import settings


class SupabaseNotConfigured(RuntimeError):
    pass


@lru_cache
def get_supabase() -> Client:
    if not settings.SUPABASE_URL or not settings.SUPABASE_SECRET_KEY:
        raise SupabaseNotConfigured("Supabase is not configured")
    return create_client(settings.SUPABASE_URL, settings.SUPABASE_SECRET_KEY)


class _LazyClient:
    def table(self, name: str):
        return get_supabase().table(name)


supabase = _LazyClient()
