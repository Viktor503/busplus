from sqlalchemy import String, Integer, Date, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from .base import Base


class BookingRule(Base):
    """
    Defines booking rules for on-demand services.
    File: booking_rules.txt (Optional)
    Primary key: booking_rule_id
    """
    __tablename__ = "booking_rules"

    booking_rule_id: Mapped[str] = mapped_column(String, primary_key=True)
    # 0=real time, 1=same-day advance notice, 2=prior day(s)
    booking_type: Mapped[int] = mapped_column(Integer, nullable=False)
    prior_notice_duration_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    prior_notice_duration_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    prior_notice_last_day: Mapped[int | None] = mapped_column(Integer, nullable=True)
    prior_notice_last_time: Mapped[str | None] = mapped_column(String, nullable=True)
    prior_notice_start_day: Mapped[int | None] = mapped_column(Integer, nullable=True)
    prior_notice_start_time: Mapped[str | None] = mapped_column(String, nullable=True)
    prior_notice_service_id: Mapped[str | None] = mapped_column(String, nullable=True)
    message: Mapped[str | None] = mapped_column(String, nullable=True)
    pickup_message: Mapped[str | None] = mapped_column(String, nullable=True)
    drop_off_message: Mapped[str | None] = mapped_column(String, nullable=True)
    phone_number: Mapped[str | None] = mapped_column(String, nullable=True)
    info_url: Mapped[str | None] = mapped_column(String, nullable=True)
    booking_url: Mapped[str | None] = mapped_column(String, nullable=True)


class LocationGroup(Base):
    """
    Defines groups of stops for on-demand pickup/drop-off.
    File: location_groups.txt (Optional)
    Primary key: location_group_id
    """
    __tablename__ = "location_groups"

    location_group_id: Mapped[str] = mapped_column(String, primary_key=True)
    location_group_name: Mapped[str | None] = mapped_column(String, nullable=True)


class LocationGroupStop(Base):
    """
    Assigns stops to location groups.
    File: location_group_stops.txt (Optional)
    Primary key: (*)
    """
    __tablename__ = "location_group_stops"

    location_group_id: Mapped[str] = mapped_column(
        String, ForeignKey("location_groups.location_group_id"), primary_key=True
    )
    stop_id: Mapped[str] = mapped_column(
        String, ForeignKey("stops.stop_id"), primary_key=True
    )


class FeedInfo(Base):
    """
    Contains metadata about the GTFS dataset.
    File: feed_info.txt (Conditionally Required)
    Primary key: none (single row; using an autoincrement surrogate key)
    """
    __tablename__ = "feed_info"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    feed_publisher_name: Mapped[str] = mapped_column(String, nullable=False)
    feed_publisher_url: Mapped[str] = mapped_column(String, nullable=False)
    feed_lang: Mapped[str] = mapped_column(String, nullable=False)
    default_lang: Mapped[str | None] = mapped_column(String, nullable=True)
    feed_start_date: Mapped[Date | None] = mapped_column(Date, nullable=True)
    feed_end_date: Mapped[Date | None] = mapped_column(Date, nullable=True)
    feed_version: Mapped[str | None] = mapped_column(String, nullable=True)
    feed_contact_email: Mapped[str | None] = mapped_column(String, nullable=True)
    feed_contact_url: Mapped[str | None] = mapped_column(String, nullable=True)


class Translation(Base):
    """
    Provides translations for text fields.
    File: translations.txt (Optional)
    Primary key: (table_name, field_name, language, record_id, record_sub_id, field_value)
    """
    __tablename__ = "translations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # agency|stops|routes|trips|stop_times|pathways|levels|feed_info|attributions
    table_name: Mapped[str] = mapped_column(String, nullable=False)
    field_name: Mapped[str] = mapped_column(String, nullable=False)
    language: Mapped[str] = mapped_column(String, nullable=False)
    translation: Mapped[str] = mapped_column(String, nullable=False)
    record_id: Mapped[str | None] = mapped_column(String, nullable=True)
    record_sub_id: Mapped[str | None] = mapped_column(String, nullable=True)
    field_value: Mapped[str | None] = mapped_column(String, nullable=True)


class Attribution(Base):
    """
    Defines attributions applied to the dataset.
    File: attributions.txt (Optional)
    Primary key: attribution_id
    """
    __tablename__ = "attributions"

    attribution_id: Mapped[str] = mapped_column(String, primary_key=True)
    agency_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("agency.agency_id"), nullable=True
    )
    route_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("routes.route_id"), nullable=True
    )
    trip_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("trips.trip_id"), nullable=True
    )
    organization_name: Mapped[str] = mapped_column(String, nullable=False)
    # 0/None=no, 1=yes
    is_producer: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_operator: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_authority: Mapped[int | None] = mapped_column(Integer, nullable=True)
    attribution_url: Mapped[str | None] = mapped_column(String, nullable=True)
    attribution_email: Mapped[str | None] = mapped_column(String, nullable=True)
    attribution_phone: Mapped[str | None] = mapped_column(String, nullable=True)
