from sqlalchemy import Boolean, Column, Integer, String

from .base import Base


class User(Base):
    """
    Represents a user in the system.
    Primary key: id
    """

    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String)
    admin = Column(Boolean)
    password_hash = Column(String)
