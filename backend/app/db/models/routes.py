from sqlalchemy import String, Integer, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base


class Route(Base):
    """
    Represents a transit route.
    File: routes.txt (Required)
    Primary key: route_id
    """
    __tablename__ = "routes"

    route_id: Mapped[str] = mapped_column(String, primary_key=True)
    agency_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("agency.agency_id"), nullable=True
    )
    route_short_name: Mapped[str | None] = mapped_column(String, nullable=True)
    route_long_name: Mapped[str | None] = mapped_column(String, nullable=True)
    route_desc: Mapped[str | None] = mapped_column(String, nullable=True)
    # 0=Tram, 1=Subway, 2=Rail, 3=Bus, 4=Ferry, 5=Cable tram,
    # 6=Aerial lift, 7=Funicular, 11=Trolleybus, 12=Monorail
    route_type: Mapped[int] = mapped_column(Integer, nullable=False)
    route_url: Mapped[str | None] = mapped_column(String, nullable=True)
    route_color: Mapped[str | None] = mapped_column(String, nullable=True)
    route_text_color: Mapped[str | None] = mapped_column(String, nullable=True)
    route_sort_order: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # 0=continuous, 1/None=no continuous, 2=phone agency, 3=coordinate with driver
    continuous_pickup: Mapped[int | None] = mapped_column(Integer, nullable=True)
    continuous_drop_off: Mapped[int | None] = mapped_column(Integer, nullable=True)
    network_id: Mapped[str | None] = mapped_column(String, nullable=True)
    # 0/None=no info, 1=supported, 2=not supported
    cemv_support: Mapped[int | None] = mapped_column(Integer, nullable=True)

    agency: Mapped["Agency | None"] = relationship("Agency", back_populates="routes")
    trips: Mapped[list["Trip"]] = relationship("Trip", back_populates="route")
    fare_rules: Mapped[list["FareRule"]] = relationship("FareRule", back_populates="route")
