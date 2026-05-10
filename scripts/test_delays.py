#!/usr/bin/env python3
"""
Generate delay reports using real route/trip/stop data from the database.

For each route with usable trips and stops, the script creates a route-specific
mean and standard deviation by adding a random offset to the base values.
Each user is assigned a route, three random stops from that route, and then
multiple delays are reported against random trips on that route.
"""

import argparse
import asyncio
import random
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Tuple

import requests

# Add the project to path for database access
sys.path.insert(0, "/home/vektor/programs/progrendszerek/busplus")

from sqlalchemy import distinct, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from backend.app.db.models.routes import Route
from backend.app.db.models.trips import StopTime, Trip
from backend.app.dependencies import settings


@dataclass
class RouteProfile:
    trip_ids: List[str]
    stop_ids: List[str]
    mean_delay: int
    std_delay: int


class DelayTester:
    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        num_users: int = 20,
        num_delays_per_user: int = 20,
        mean_delay: int = 300,
        std_delay: int = 60,
    ):
        self.base_url = base_url.rstrip("/")
        self.num_users = num_users
        self.num_delays_per_user = num_delays_per_user
        self.mean_delay = mean_delay
        self.std_delay = std_delay
        self.users: List[Tuple[str, str, str]] = []
        self.route_profiles: Dict[str, RouteProfile] = {}

    def create_user(self, user_num: int) -> bool:
        email = f"testuser{user_num}@test.com"
        password = f"password{user_num}"

        print(f"🔵 Creating user {user_num}: {email}", end=" ... ")

        try:
            response = requests.post(
                f"{self.base_url}/register",
                json={"email": email, "password": password},
                timeout=10,
            )

            if response.status_code == 400:
                print("(exists, logging in)", end=" ... ")
                return self._login_user(email, password)

            response.raise_for_status()
            data = response.json()
            token = data.get("access_token")

            if not token:
                print("❌ No token received")
                print(f"   Response: {data}")
                return False

            self.users.append((email, password, token))
            print("✅ Success")
            return True
        except requests.exceptions.RequestException as e:
            print(f"❌ Error: {e}")
            return False

    def _login_user(self, email: str, password: str) -> bool:
        try:
            response = requests.post(
                f"{self.base_url}/login/json",
                json={"email": email, "password": password},
                timeout=10,
            )
            response.raise_for_status()
            data = response.json()
            token = data.get("access_token")

            if not token:
                print("❌ No token received")
                print(f"   Response: {data}")
                return False

            self.users.append((email, password, token))
            print("✅ Logged in")
            return True
        except requests.exceptions.RequestException as e:
            print(f"❌ Login failed: {e}")
            return False

    def create_all_users(self) -> bool:
        print("=" * 60)
        print("PHASE 1: Creating Users")
        print("=" * 60)
        print()

        success_count = 0
        for i in range(1, self.num_users + 1):
            if self.create_user(i):
                success_count += 1

        print()
        print(f"✅ Successfully created {success_count}/{self.num_users} users")
        print()
        return success_count > 0

    def _route_mean_delay(self, route_id: str) -> int:
        return max(0, self.mean_delay + random.randint(-60, 60))

    def _route_std_delay(self, route_id: str) -> int:
        return max(1, self.std_delay + random.randint(-20, 20))

    def _generate_delays_for_route(self, route_id: str, count: int) -> List[int]:
        profile = self.route_profiles[route_id]
        delays = []
        for _ in range(count):
            delay = int(random.gauss(profile.mean_delay, profile.std_delay))
            delays.append(max(0, delay))
        return delays

    def report_delay(self, token: str, delay_seconds: int, trip_id: str, route_id: str, stop_id: str) -> bool:
        current_time = datetime.now(timezone.utc).replace(tzinfo=None)
        planned_arrival = current_time - timedelta(seconds=delay_seconds)

        try:
            response = requests.post(
                f"{self.base_url}/delays/report-with-time",
                json={
                    "trip_id": trip_id,
                    "route_id": route_id,
                    "stop_id": stop_id,
                    "planned_arrival": planned_arrival.isoformat(),
                    "current_time": current_time.isoformat(),
                },
                headers={"Authorization": f"Bearer {token}"},
                timeout=10,
            )

            if response.status_code != 201:
                print(f"    ❌ Failed to report delay (HTTP {response.status_code})")
                try:
                    print(f"       Response: {response.json()}")
                except Exception:
                    print(f"       Response: {response.text}")
                return False

            return True
        except requests.exceptions.RequestException as e:
            print(f"    ❌ Failed to report delay: {e}")
            return False

    def report_all_delays(self) -> int:
        print("=" * 60)
        print("PHASE 2: Users Reporting Delays")
        print("=" * 60)
        print()

        if not self.route_profiles:
            print("❌ No usable route/trip/stop data loaded. Aborting delay reporting.")
            return 0

        total_reported = 0
        route_ids = list(self.route_profiles.keys())

        for user_idx, (email, password, token) in enumerate(self.users, 1):
            route_id = random.choice(route_ids)
            profile = self.route_profiles[route_id]
            selected_stops = random.sample(profile.stop_ids, k=min(3, len(profile.stop_ids)))
            delays = self._generate_delays_for_route(route_id, self.num_delays_per_user)

            print(f"👤 User {user_idx} ({email}) reporting {self.num_delays_per_user} delays:")
            print(
                f"  Route {route_id}: mean={profile.mean_delay}s, std={profile.std_delay}s; "
                f"stops={', '.join(selected_stops)}"
            )

            for delay_idx, delay in enumerate(delays, 1):
                trip_id = random.choice(profile.trip_ids)
                stop_id = random.choice(selected_stops)

                if self.report_delay(token, delay, trip_id, route_id, stop_id):
                    print(
                        f"  ✅ Delay {delay_idx}: {delay}s "
                        f"(Trip: {trip_id}, Route: {route_id}, Stop: {stop_id})"
                    )
                    total_reported += 1
                else:
                    print(f"  ❌ Delay {delay_idx}: {delay}s (FAILED)")

            print()

        return total_reported

    async def _load_real_route_data(self) -> bool:
        engine = create_async_engine(settings.db_url, echo=False)
        async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

        try:
            async with async_session() as session:
                route_result = await session.execute(select(Route.route_id))
                route_ids = [row[0] for row in route_result.all()]

                for route_id in route_ids:
                    trip_result = await session.execute(
                        select(Trip.trip_id).where(Trip.route_id == route_id)
                    )
                    trip_ids = [row[0] for row in trip_result.all()]

                    stop_result = await session.execute(
                        select(distinct(StopTime.stop_id))
                        .join(Trip, StopTime.trip_id == Trip.trip_id)
                        .where(Trip.route_id == route_id, StopTime.stop_id.is_not(None))
                    )
                    stop_ids = [row[0] for row in stop_result.all() if row[0] is not None]

                    if trip_ids and stop_ids:
                        self.route_profiles[route_id] = RouteProfile(
                            trip_ids=trip_ids,
                            stop_ids=stop_ids,
                            mean_delay=self._route_mean_delay(route_id),
                            std_delay=self._route_std_delay(route_id),
                        )

            if not self.route_profiles:
                print("⚠️  No routes found with both trips and stop times.")
                return False

            print(f"✅ Loaded {len(self.route_profiles)} usable routes with trips and stops")
            return True
        except Exception as e:
            print(f"⚠️  Could not load real route/trip/stop data: {e}")
            return False
        finally:
            await engine.dispose()

    def run(self) -> None:
        print()
        print("🚌 DELAY REPORTING TEST")
        print(f"   Base URL: {self.base_url}")
        print(f"   Users to create: {self.num_users}")
        print(f"   Delays per user: {self.num_delays_per_user}")
        print(f"   Base delay distribution: μ={self.mean_delay}s, σ={self.std_delay}s")
        print()

        print("Loading real route/trip/stop data from database...")
        if not asyncio.run(self._load_real_route_data()):
            print("❌ Could not load usable route/trip/stop data. Aborting.")
            return

        if not self.create_all_users():
            print("❌ Failed to create any users. Aborting.")
            return

        total_reported = self.report_all_delays()

        print("=" * 60)
        print("TEST COMPLETE")
        print("=" * 60)
        print(f"✅ Created {len(self.users)} users")
        print(f"✅ Reported {total_reported}/{len(self.users) * self.num_delays_per_user} delays")
        print(f"📊 Base distribution: Normal(μ={self.mean_delay}s, σ={self.std_delay}s)")
        print("📊 Route-specific delays use mean offset [-60, 60] and std offset [-20, 20]")
        print()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create test users and have them report delays with normal distribution"
    )
    parser.add_argument("--url", default="http://localhost:8000", help="Base URL of the API")
    parser.add_argument("--users", type=int, default=20, help="Number of users to create")
    parser.add_argument("--delays", type=int, default=20, help="Number of delays per user")
    parser.add_argument("--mean", type=int, default=300, help="Base mean delay in seconds")
    parser.add_argument("--std", type=int, default=60, help="Base standard deviation in seconds")

    args = parser.parse_args()

    tester = DelayTester(
        base_url=args.url,
        num_users=args.users,
        num_delays_per_user=args.delays,
        mean_delay=args.mean,
        std_delay=args.std,
    )
    tester.run()


if __name__ == "__main__":
    main()
