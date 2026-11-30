from enum import Enum
from typing import Any, Optional
from datetime import datetime

from pydantic import BaseModel, Field, ConfigDict


class NotificationChannel(str, Enum):
    """Канал доставки уведомления."""
    EMAIL = "email"
    SMS = "sms"
    PUSH = "push"


class NotificationRequest(BaseModel):
    """Входящий запрос на отправку уведомления (внутренний API).

    Совместим с вызовом из transport-service / utility-service:
        POST /notifications
        {
            "user_id": 42,
            "title": "Парковка забронирована",
            "message": "...",
            "source": "transport-service"
        }
    """

    user_id: int = Field(..., description="ID пользователя, которому шлём уведомление")
    title: str = Field(..., min_length=1, max_length=200)
    message: str = Field(..., min_length=1, max_length=4000)
    source: Optional[str] = Field(None, description="Кто отправил (имя сервиса)")
    channels: list[NotificationChannel] = Field(default_factory=lambda: [NotificationChannel.PUSH])
    # Если у отправителя уже есть контакт — можно передать его напрямую,
    # тогда notification-service не будет ходить в auth-service.
    recipient_override: Optional[str] = None
    metadata: Optional[dict[str, Any]] = None


class NotificationResponse(BaseModel):
    """Ответ на запрос отправки."""
    status: str
    task_id: str


# Уведомление для фронта (inbox).
class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    title: str
    message: str
    source: Optional[str]
    is_read: bool
    created_at: datetime
