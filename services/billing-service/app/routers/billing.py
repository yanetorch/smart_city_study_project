from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from ..database import get_db
from ..models import Invoice, Payment, InvoiceStatus
from ..auth import CurrentUser, get_current_user
from ..config import settings
from decimal import Decimal
from fastapi import Header
from pydantic import BaseModel, Field
import logging

log = logging.getLogger("uvicorn.error")

def verify_internal_api_key(x_api_key: str | None = Header(None)):
    if not x_api_key or x_api_key != settings.SERVICE_API_KEY:
        raise HTTPException(403, "Invalid service key")

router = APIRouter()


class PaymentCreate(BaseModel):
    invoice_id: int
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


@router.get("/accounts/{user_id}/invoices")
async def get_invoices(
        user_id: int,
        db: AsyncSession = Depends(get_db),
        current_user: CurrentUser = Depends(get_current_user)
):
    # 1. Проверка прав: пользователь может смотреть только свои счета
    if current_user.id != user_id:
        raise HTTPException(status_code=403, detail="Доступ к чужим счетам запрещен")

    # 2. Ищем счета по username (исправленная переменная!)
    result = await db.execute(select(Invoice).where(Invoice.user_id == current_user.username))
    return result.scalars().all()


@router.post("/payments", status_code=201)
async def create_payment(
        payment: PaymentCreate,
        db: AsyncSession = Depends(get_db),
        current_user: CurrentUser = Depends(get_current_user)
):
    # 1. Ищем счет по ID
    result = await db.execute(select(Invoice).where(Invoice.id == payment.invoice_id).with_for_update())
    invoice = result.scalar_one_or_none()

    if not invoice:
        raise HTTPException(status_code=404, detail="Счет не найден")

    # 2. Проверка: нельзя оплатить чужой счет (сравниваем username)
    if invoice.user_id != current_user.username:
        raise HTTPException(status_code=403, detail="Нельзя оплатить чужой счет")

    if invoice.status == InvoiceStatus.PAID:
        raise HTTPException(status_code=400, detail="Счет уже оплачен")

    # 3. Создаем платеж и обновляем статус счета
    if payment.amount != Decimal(str(invoice.amount)):
        raise HTTPException(422, "Сумма не совпадает со счётом")
    new_payment = Payment(invoice_id=payment.invoice_id, amount=payment.amount)
    invoice.status = InvoiceStatus.PAID

    db.add(new_payment)
    await db.commit()
    log.info("Payment %s completed for invoice %s", new_payment.id, invoice.id)
    return {"message": "Платеж успешно проведен", "payment_id": new_payment.id}


@router.post("/payments/webhook/success")
async def payment_webhook(
        invoice_id: int,
        db: AsyncSession = Depends(get_db),
        is_internal: bool = Depends(verify_internal_api_key)
):
    result = await db.execute(select(Invoice).where(Invoice.id == invoice_id).with_for_update())
    invoice = result.scalar_one_or_none()
    if not invoice:
        raise HTTPException(status_code=404, detail="Счет не найден")

    if invoice.status != InvoiceStatus.PAID:
        db.add(Payment(invoice_id=invoice.id, amount=invoice.amount))
        invoice.status = InvoiceStatus.PAID
        await db.commit()
        log.info("Webhook completed for invoice %s", invoice.id)
    return {"message": "Статус счета обновлен через webhook"}
