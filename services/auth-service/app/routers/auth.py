import logging
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import User
from app.schemas import LoginRequest, Token, UserCreate, UserPrivate
from app.security import create_token, hash_password, verify_password

# убрал префикс /auth, так как конфилктует с фронт
router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/register", response_model=UserPrivate, status_code=status.HTTP_201_CREATED)
async def register(data: UserCreate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(User).where(
            or_(User.username == data.username, User.email == data.email)
        )
    )
    existing = result.scalars().first()

    if existing is not None:
        raise HTTPException(409, "Username or email already taken")

    if len(data.password.encode()) > 72:
        raise HTTPException(422, "Password exceeds 72 UTF-8 bytes")

    user = User(
        username=data.username,
        email=data.email,
        hashed_password=hash_password(data.password),
    )

    db.add(user)
    try:
        await db.commit()
        await db.refresh(user)
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "Username or email already taken")

    logging.getLogger("uvicorn.error").info("Registered user %s", user.id)
    return user


@router.post("/login", response_model=Token)
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.username == data.username))
    user = result.scalar_one_or_none()

    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(401, "Invalid credentials") 

    logging.getLogger("uvicorn.error").info("Login succeeded for user %s", user.id)
    return Token(access_token = create_token(user.username))
