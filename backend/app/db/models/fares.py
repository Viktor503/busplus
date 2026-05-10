from sqlalchemy import String, Integer, Float, Numeric, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base

class FareAttribute(Base):
    """
    Defines a fare class.
    File: fare_attributes.txt (Optional)
    Primary key: fare_id
    """
    __tablename__ = "fare_attributes"

    fare_id: Mapped[str] = mapped_column(String, primary_key=True)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    currency_type: Mapped[str] = mapped_column(String, nullable=False)
    # 0=on board, 1=before boarding
    payment_method: Mapped[int] = mapped_column(Integer, nullable=False)
    # 0=none, 1=once, 2=twice, None=unlimited
    transfers: Mapped[int | None] = mapped_column(Integer, nullable=True)
    agency_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("agency.agency_id"), nullable=True
    )
    transfer_duration: Mapped[int | None] = mapped_column(Integer, nullable=True)

    agency: Mapped["Agency | None"] = relationship("Agency", back_populates="fare_attributes")
    fare_rules: Mapped[list["FareRule"]] = relationship("FareRule", back_populates="fare_attribute")


class FareRule(Base):
    """
    Specifies how fares apply to an itinerary.
    File: fare_rules.txt (Optional)
    Primary key: (*)
    """
    __tablename__ = "fare_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fare_id: Mapped[str] = mapped_column(
        String, ForeignKey("fare_attributes.fare_id"), nullable=False
    )
    route_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("routes.route_id"), nullable=True
    )
    origin_id: Mapped[str | None] = mapped_column(String, nullable=True)
    destination_id: Mapped[str | None] = mapped_column(String, nullable=True)
    contains_id: Mapped[str | None] = mapped_column(String, nullable=True)

    fare_attribute: Mapped["FareAttribute"] = relationship(
        "FareAttribute", back_populates="fare_rules"
    )
    route: Mapped["Route | None"] = relationship("Route", back_populates="fare_rules")
