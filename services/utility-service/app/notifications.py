import logging
import httpx

from app.config import settings

log = logging.getLogger(settings.SERVICE_NAME)


async def send_notification(user_id: int, title: str, message: str, channels: list[str] | None = None,) -> None:
    payload = {
        "user_id": user_id,
        "title": title,
        "message": message,
        "source": settings.SERVICE_NAME,
        "channels": channels or ["push"],
    }
    headers = {}
    if settings.INTERNAL_API_KEY:
        headers["X-Internal-Api-Key"] = settings.INTERNAL_API_KEY
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            await client.post(
                f"{settings.NOTIFICATION_SERVICE_URL}/notifications",
                json=payload,
                headers=headers,
            )
    except httpx.HTTPError as e:
        # уведомление — не критично, не валим основной поток
        import logging
        log.warning("Notification failed: %s", e)
