from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.models.user import User
from ..db.session import get_session
from ..dependencies import create_access_token, get_current_user, get_password_hash, verify_password
from ..observability import AUTH_FAILURES

router = APIRouter(tags=["users"])


class UserRegister(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=6, max_length=128)


class UserLogin(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    admin: bool


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse


class CurrentUserResponse(BaseModel):
    email: str
    authenticated: bool


def _token_response(user: User) -> dict:
    return {
        "access_token": create_access_token({"sub": user.email}),
        "token_type": "bearer",
        "user": UserResponse.model_validate(user),
    }


async def _authenticate(session: AsyncSession, email: str, password: str) -> User:
    user = (await session.execute(select(User).where(User.email == email))).scalars().first()
    if not user or not verify_password(password, user.password_hash):
        AUTH_FAILURES.labels(reason="bad_credentials").inc()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


@router.post("/register", response_model=TokenResponse)
async def register(user_data: UserRegister, session: AsyncSession = Depends(get_session)):
    existing = await session.execute(select(User).where(User.email == user_data.email))
    if existing.scalars().first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    user = User(email=user_data.email, password_hash=get_password_hash(user_data.password), admin=False)
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return _token_response(user)


@router.post("/login", response_model=TokenResponse)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(), session: AsyncSession = Depends(get_session)
):
    """OAuth2 form login (used by Swagger UI); `username` is the email."""
    return _token_response(await _authenticate(session, form_data.username, form_data.password))


@router.post("/login/json", response_model=TokenResponse)
async def login_json(user_data: UserLogin, session: AsyncSession = Depends(get_session)):
    return _token_response(await _authenticate(session, user_data.email, user_data.password))


@router.get("/me", response_model=CurrentUserResponse)
async def read_user_me(current_user: dict = Depends(get_current_user)):
    return {"email": current_user["email"], "authenticated": True}
