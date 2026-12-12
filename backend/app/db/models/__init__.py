"""
GTFS SQLAlchemy Declarative Models
====================================
Covers all files from the GTFS static specification.

File mapping
------------
base.py            → Base (DeclarativeBase)
agency.py          → Agency
stops.py           → Stop
routes.py          → Route
trips.py           → Trip, StopTime
calendar.py        → Calendar, CalendarDate
fares.py           → FareAttribute, FareRule,          (Fares V1)
                     RiderCategory, FareMedia,          (Fares V2)
                     FareProduct, Timeframe,
                     Area, StopArea, Network,
                     RouteNetwork, FareLegRule,
                     FareLegJoinRule, FareTransferRule
infrastructure.py  → Shape, Frequency, Transfer,
                     Level, Pathway
misc.py            → BookingRule, LocationGroup,
                     LocationGroupStop, FeedInfo,
                     Translation, Attribution
user.py            → User
late.py            → Late
"""

from .agency import Agency
from .base import Base
from .calendar import Calendar, CalendarDate
from .fares import (
    FareAttribute,
    FareRule,
)
from .infrastructure import Frequency, Level, Pathway, Shape, Transfer
from .late import Late
from .misc import (
    Attribution,
    BookingRule,
    FeedInfo,
    LocationGroup,
    LocationGroupStop,
    Translation,
)
from .routes import Route
from .stops import Stop
from .trips import StopTime, Trip
from .user import User

__all__ = [
    "Base",
    "Agency",
    "Stop",
    "Route",
    "Trip",
    "StopTime",
    "Calendar",
    "CalendarDate",
    "FareAttribute",
    "FareRule",
    "Shape",
    "Frequency",
    "Transfer",
    "Level",
    "Pathway",
    "BookingRule",
    "LocationGroup",
    "LocationGroupStop",
    "FeedInfo",
    "Translation",
    "Attribution",
    "User",
    "Late",
]
