from sqlalchemy import Date, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Calendar(Base):
    """
    Represents service availability by day of week over a date range.
    File: calendar.txt (Conditionally Required)
    Primary key: service_id
    """

    __tablename__ = "calendar"

    service_id: Mapped[str] = mapped_column(String, primary_key=True)
    # 1=available, 0=not available
    monday: Mapped[int] = mapped_column(Integer, nullable=False)
    tuesday: Mapped[int] = mapped_column(Integer, nullable=False)
    wednesday: Mapped[int] = mapped_column(Integer, nullable=False)
    thursday: Mapped[int] = mapped_column(Integer, nullable=False)
    friday: Mapped[int] = mapped_column(Integer, nullable=False)
    saturday: Mapped[int] = mapped_column(Integer, nullable=False)
    sunday: Mapped[int] = mapped_column(Integer, nullable=False)
    start_date: Mapped[Date] = mapped_column(Date, nullable=False)
    end_date: Mapped[Date] = mapped_column(Date, nullable=False)


class CalendarDate(Base):
    """
    Represents exceptions to the default service calendar.
    File: calendar_dates.txt (Conditionally Required)
    Primary key: (service_id, date)
    """

    __tablename__ = "calendar_dates"

    service_id: Mapped[str] = mapped_column(String, primary_key=True)
    date: Mapped[Date] = mapped_column(Date, primary_key=True)
    # 1=service added, 2=service removed
    exception_type: Mapped[int] = mapped_column(Integer, nullable=False)
