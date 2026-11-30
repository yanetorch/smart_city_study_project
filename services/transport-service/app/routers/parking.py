import logging
import math
import httpx
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.dependencies import CurrentUser, get_current_user
from app.models import Parking, ParkingReservation
from app.notifications import send_notification
from app.schemas import ParkingOut, ReservationCreate, ReservationOut

log = logging.getLogger(settings.SERVICE_NAME)

router = APIRouter(prefix="/parking", tags=["parking"])

MAX_HOURS = 24

def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _busy_now_subquery():
    """Сколько мест на каждой парковке занято бронями прямо сейчас."""
    now = func.now()
    return (
        select(ParkingReservation.parking_id, func.count().label("busy"))
        .where(
            ParkingReservation.status == "active",
            ParkingReservation.start_time <= now,
            ParkingReservation.end_time > now,
        )
        .group_by(ParkingReservation.parking_id)
        .subquery()
    )


def _to_out(parking: Parking, busy: int) -> ParkingOut:
    return ParkingOut(
        id=parking.id,
        name=parking.name,
        address=parking.address,
        latitude=parking.latitude,
        longitude=parking.longitude,
        total_spots=parking.total_spots,
        free_spots=max(parking.total_spots - busy, 0),
        price_per_hour=parking.price_per_hour,
    )


@router.get("", response_model=list[ParkingOut])
async def list_parkings(db: AsyncSession = Depends(get_db)):
    """Информация о парковках, включая количество свободных мест."""
    busy = _busy_now_subquery()
    stmt = (
        select(Parking, func.coalesce(busy.c.busy, 0))
        .outerjoin(busy, busy.c.parking_id == Parking.id)
        .order_by(Parking.id)
    )
    result = await db.execute(stmt)
    return [_to_out(p, b) for p, b in result.all()]


@router.get("/{parking_id}", response_model=ParkingOut)
async def get_parking(parking_id: int, db: AsyncSession = Depends(get_db)):
    busy = _busy_now_subquery()
    stmt = (
        select(Parking, func.coalesce(busy.c.busy, 0))
        .outerjoin(busy, busy.c.parking_id == Parking.id)
        .where(Parking.id == parking_id)
    )
    row = (await db.execute(stmt)).first()
    if row is None:
        raise HTTPException(404, "Parking not found")
    return _to_out(*row)


@router.post("/{parking_id}/reserve", response_model=ReservationOut, status_code=status.HTTP_201_CREATED)
async def reserve_spot(
    parking_id: int,
    data: ReservationCreate,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Бронирование парковочного места (нужен JWT)."""
    now = datetime.now(timezone.utc)
    start = _as_utc(data.start_time or now)
    if start < now - timedelta(minutes=5):
        raise HTTPException(400, "Start time is in the past")

    if (data.hours is None) == (data.end_time is None):
        raise HTTPException(400, "Specify either hours or end_time")
    if data.end_time is not None:
        end = _as_utc(data.end_time)
        if end <= start:
            raise HTTPException(400, "End time must be after start time")
        if end - start > timedelta(hours=MAX_HOURS):
            raise HTTPException(400, f"Reservation cannot be longer than {MAX_HOURS} hours")
        hours = math.ceil((end - start).total_seconds() / 3600)
    else:
        hours = data.hours
        end = start + timedelta(hours=hours)

    parking = await db.get(Parking, parking_id, with_for_update=True)
    if parking is None:
        raise HTTPException(404, "Parking not found")

    overlapping = await db.scalar(
        select(func.count())
        .select_from(ParkingReservation)
        .where(
            ParkingReservation.parking_id == parking_id,
            ParkingReservation.status == "active",
            ParkingReservation.start_time < end,
            ParkingReservation.end_time > start,
        )
    )
    if overlapping >= parking.total_spots:
        log.info("Reservation rejected: parking %s is full for %s - %s", parking_id, start, end)
        raise HTTPException(409, "No free spots for the selected time")

    reservation = ParkingReservation(
        parking_id=parking_id,
        user_id=user.id,
        car_number=data.car_number.upper(),
        start_time=start,
        end_time=end,
        total_price=parking.price_per_hour * hours,
        status="active",
    )
    db.add(reservation)
    await db.commit()
    await db.refresh(reservation)

    log.info(
        "Reservation %s created: user=%s parking=%s car=%s %s - %s",
        reservation.id, user.id, parking_id, reservation.car_number, start, end,
    )

    # создание счёта в billing
    invoice_id = await _create_invoice(reservation, parking.name, user.id)
    if invoice_id:
        reservation.invoice_id = invoice_id
        await db.commit()
        await db.refresh(reservation)

    message = (
        f"{parking.name}: место забронировано с {start:%d.%m %H:%M} до {end:%d.%m %H:%M} (UTC), "
        f"стоимость {reservation.total_price} руб."
    )
    if invoice_id:
        message += f" Счёт №{invoice_id} выставлен."
    await send_notification(
        user.id,
        "Парковка забронирована",
        message,
        channels=["push", "email"],
    )
    return reservation


async def _create_invoice(reservation: ParkingReservation, parking_name: str, user_id: int) -> int | None:
    """Создать счёт в billing. Возвращает invoice_id или None (billing недоступен/ошибка)."""
    if not settings.BILLING_SERVICE_URL:
        return None

    headers = {}
    if settings.INTERNAL_API_KEY:
        headers["X-Internal-Api-Key"] = settings.INTERNAL_API_KEY

    payload = {
        "user_id": user_id,
        "amount": float(reservation.total_price),
        "description": f"Бронь №{reservation.id} — {parking_name}",
        "external_id": f"reservation:{reservation.id}",
        "source": "transport",
    }
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            resp = await client.post(
                f"{settings.BILLING_SERVICE_URL}/invoices",
                json=payload,
                headers=headers,
            )
            if resp.status_code in (200, 201):
                return resp.json().get("id")
            log.warning("Invoice creation failed: %s %s", resp.status_code, resp.text)
    except httpx.HTTPError as e:
        log.warning("Billing service unavailable: %s", e)
    return None
