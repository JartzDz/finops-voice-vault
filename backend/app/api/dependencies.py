from secrets import compare_digest

from fastapi import Header, HTTPException

from app.core.config import settings


def require_admin_key(x_admin_key: str | None = Header(default=None)) -> None:
    if not settings.ADMIN_API_KEY:
        raise HTTPException(status_code=503, detail="Administrative access is not configured")
    if not x_admin_key or not compare_digest(x_admin_key.encode("utf-8"), settings.ADMIN_API_KEY.encode("utf-8")):
        raise HTTPException(status_code=403, detail="Invalid administrative credentials")
