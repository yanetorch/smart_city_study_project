import logging
from app.notifications import send_notification
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.dependencies import CurrentUser, get_current_user
from app.models import Parking, ParkingReservation
from app.schemas import ReservationOut

log = logging.getLogger(settings.SERVICE_NAME)

router = APIRouter(prefix="/reservations", tags=["reservations"])


@router.get("/my", response_model=list[ReservationOut])
async def my_reservations(user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Брони текущего пользователя."""
    result = await db.execute(
        select(ParkingReservation, Parking.name)
        .join(Parking, Parking.id == ParkingReservation.parking_id)
        .where(ParkingReservation.user_id == user.id, ParkingReservation.status != "cancelled")
        .order_by(ParkingReservation.start_time.desc())
    )
    rows = result.all()
    return [
        ReservationOut(
            id=res.id, parking_id=res.parking_id, parking_name=name,
            user_id=res.user_id, car_number=res.car_number,
            start_time=res.start_time, end_time=res.end_time,
            total_price=res.total_price, status=res.status, created_at=res.created_at,
            invoice_id=res.invoice_id,
        )
        for res, name in rows
    ]


@router.post("/{reservation_id}/cancel", response_model=ReservationOut)
async def cancel_reservation(
    reservation_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Отмена своей брони — место снова становится свободным."""
    reservation = await db.get(ParkingReservation, reservation_id)
    if reservation is None:
        raise HTTPException(404, "Reservation not found")
    if reservation.user_id != user.id:
        raise HTTPException(403, "This is not your reservation")
    if reservation.status != "active":
        raise HTTPException(409, "Reservation is already cancelled")

    reservation.status = "cancelled"
    await db.commit()
    await db.refresh(reservation)
    log.info("Reservation %s cancelled by user %s", reservation_id, user.id)
    #  Уведомление об отмене
    await send_notification(
        user.id,
        "Бронирование отменено",
        f"Бронь №{reservation.id} на парковке отменена. "
        f"Место освобождено.",
        channels=["push", "email"]
    )
    return reservation
