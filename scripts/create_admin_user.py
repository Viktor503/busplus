#!/usr/bin/env python3
"""
Script to create an admin user in the database.
Usage: python scripts/create_admin_user.py
"""

import asyncio
import sys
import os

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from backend.app.dependencies import get_password_hash, settings
from backend.app.db.models.user import User
from backend.app.db.models.base import Base
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy import select


async def create_admin():
    """Create admin user"""
    email = input("Email: ").strip()
    if not email:
        print("Email required!")
        return
    
    password = input("Password: ").strip()
    if not password:
        print("Password required!")
        return
    
    # Create engine and session
    engine = create_async_engine(settings.db_url, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False)
    
    try:
        async with async_session() as session:
            # Check if user already exists
            result = await session.execute(select(User).where(User.email == email))
            existing = result.scalars().first()
            
            if existing:
                print(f"User {email} already exists!")
                return
            
            # Create admin user
            hashed_pw = get_password_hash(password)
            admin_user = User(
                email=email,
                password_hash=hashed_pw,
                admin=True
            )
            
            session.add(admin_user)
            await session.commit()
            
            print(f"✓ Admin user '{email}' created successfully!")
    
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(create_admin())
