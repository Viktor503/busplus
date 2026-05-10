from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine, AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from datetime import timedelta
import os

from ..dependencies import (
    get_password_hash,
    verify_password,
    create_access_token,
    get_current_user,
    settings,
    ACCESS_TOKEN_EXPIRE_MINUTES,
)
from ..db.models.user import User

router = APIRouter()


# Pydantic Models
class UserRegister(BaseModel):
    email: str
    password: str


class UserLogin(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    id: int
    email: str
    admin: bool

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse


class CurrentUserResponse(BaseModel):
    email: str
    authenticated: bool


# Database helper
async def get_db_session():
    """Get database session"""
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    async with async_session() as session:
        yield session
    await engine.dispose()


@router.post("/register", tags=["users"], response_model=TokenResponse)
async def register(user_data: UserRegister):
    """Register a new user"""
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    
    async with async_session() as session:
        # Check if user already exists
        result = await session.execute(select(User).where(User.email == user_data.email))
        existing_user = result.scalars().first()
        
        if existing_user:
            await engine.dispose()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )
        
        # Create new user
        hashed_password = get_password_hash(user_data.password)
        new_user = User(
            email=user_data.email,
            password_hash=hashed_password,
            admin=False
        )
        
        session.add(new_user)
        await session.commit()
        await session.refresh(new_user)
        
        # Create access token
        access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": new_user.email},
            expires_delta=access_token_expires
        )
        
        await engine.dispose()
        
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user": UserResponse.from_orm(new_user)
        }


@router.post("/login", tags=["users"], response_model=TokenResponse)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """Login user and return JWT token (OAuth2 form data)"""
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    
    async with async_session() as session:
        # Find user by email (using username field from form)
        result = await session.execute(select(User).where(User.email == form_data.username))
        user = result.scalars().first()
        
        if not user or not verify_password(form_data.password, user.password_hash):
            await engine.dispose()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Create access token
        access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": user.email},
            expires_delta=access_token_expires
        )
        
        await engine.dispose()
        
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user": UserResponse.from_orm(user)
        }


@router.post("/login/json", tags=["users"], response_model=TokenResponse)
async def login_json(user_data: UserLogin):
    """Login user and return JWT token (JSON body)"""
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    
    async with async_session() as session:
        # Find user by email
        result = await session.execute(select(User).where(User.email == user_data.email))
        user = result.scalars().first()
        
        if not user or not verify_password(user_data.password, user.password_hash):
            await engine.dispose()
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Create access token
        access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": user.email},
            expires_delta=access_token_expires
        )
        
        await engine.dispose()
        
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user": UserResponse.from_orm(user)
        }


@router.get("/me", tags=["users"], response_model=CurrentUserResponse)
async def read_user_me(current_user: dict = Depends(get_current_user)):
    """Get current authenticated user info"""
    return {
        "email": current_user["email"],
        "authenticated": True
    }


@router.get("/users/", tags=["users"])
async def read_users():
    return [{"username": "Rick"}, {"username": "Morty"}]


@router.get("/users/{username}", tags=["users"])
async def read_user(username: str):
    return {"username": username}