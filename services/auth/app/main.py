import logging
import uuid

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import SessionLocal, get_db
from app.models import User
from app.schemas import TokenResponse, UserCreate, UserOut
from app.security import create_access_token, hash_password, verify_password

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="WorkNomad Auth Service", version="1.0.0")


@app.on_event("startup")
async def startup() -> None:
    async with SessionLocal() as session:
        if settings.seed_admin_email and settings.seed_admin_password:
            res = await session.execute(select(User).where(User.email == settings.seed_admin_email.lower()))
            if res.scalar_one_or_none() is None:
                user = User(
                    id=uuid.uuid4(),
                    email=settings.seed_admin_email.lower(),
                    hashed_password=hash_password(settings.seed_admin_password),
                    role="admin",
                )
                session.add(user)
                await session.commit()
                logger.info("Seeded admin user %s", settings.seed_admin_email)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "auth"}


@app.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, db: AsyncSession = Depends(get_db)):
    email = payload.email.lower()
    existing = await db.execute(select(User).where(User.email == email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already registered")
    user = User(
        id=uuid.uuid4(),
        email=email,
        hashed_password=hash_password(payload.password),
        role="user",
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@app.post("/token", response_model=TokenResponse)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    res = await db.execute(select(User).where(User.email == form_data.username.lower()))
    user = res.scalar_one_or_none()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Inactive user")
    token = create_access_token(str(user.id), user.role)
    return TokenResponse(access_token=token)
