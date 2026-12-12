from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Agency(Base):
    """
    Represents a transit brand / agency.
    File: agency.txt (Required)
    Primary key: agency_id
    """

    __tablename__ = "agency"

    agency_id: Mapped[str] = mapped_column(String, primary_key=True)
    agency_name: Mapped[str] = mapped_column(String, nullable=False)
    agency_url: Mapped[str] = mapped_column(String, nullable=False)
    agency_timezone: Mapped[str] = mapped_column(String, nullable=False)
    agency_lang: Mapped[str | None] = mapped_column(String, nullable=True)
    agency_phone: Mapped[str | None] = mapped_column(String, nullable=True)
    agency_fare_url: Mapped[str | None] = mapped_column(String, nullable=True)
    agency_email: Mapped[str | None] = mapped_column(String, nullable=True)
    # 0/None=no info, 1=supported, 2=not supported
    cemv_support: Mapped[int | None] = mapped_column(Integer, nullable=True)

    routes: Mapped[list["Route"]] = relationship("Route", back_populates="agency")
    fare_attributes: Mapped[list["FareAttribute"]] = relationship("FareAttribute", back_populates="agency")
