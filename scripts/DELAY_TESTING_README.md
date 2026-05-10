# Delay Testing Scripts

This directory contains scripts to test the delay reporting functionality by creating 20 test users and having them report delays with a normal distribution.

## Prerequisites

- The backend server running (e.g., on http://localhost:8000)
- `curl` command-line tool (for bash script)
- Python 3.7+ with `requests` library (for Python script)

### Install Python Requirements

```bash
pip install requests
```

Or if using the project's virtual environment:

```bash
cd ../..
uv pip install requests
```

## Available Scripts

### 1. Python Version (Recommended)

The Python version is more robust and provides better output formatting.

**File:** `test_delays.py`

**Usage:**

```bash
# Basic usage (creates 20 users, 5 delays each with normal distribution μ=300s, σ=60s)
python3 test_delays.py

# Custom configuration
python3 test_delays.py --url http://localhost:8000 --users 20 --delays 5 --mean 300 --std 60

# Example with different parameters
python3 test_delays.py --users 10 --delays 3 --mean 180 --std 30
```

**Options:**

- `--url BASE_URL`: API base URL (default: http://localhost:8000)
- `--users NUM_USERS`: Number of users to create (default: 20)
- `--delays NUM_DELAYS_PER_USER`: Delays per user (default: 5)
- `--mean MEAN`: Mean delay in seconds (default: 300)
- `--std STD`: Standard deviation in seconds (default: 60)

**Example Output:**

```
🚌 DELAY REPORTING TEST
   Base URL: http://localhost:8000
   Users to create: 20
   Delays per user: 5
   Delay distribution: μ=300s, σ=60s

============================================================
PHASE 1: Creating Users
============================================================

🔵 Creating user 1: testuser1@test.com ... ✅ Success
🔵 Creating user 2: testuser2@test.com ... ✅ Success
...
✅ Successfully created 20/20 users

============================================================
PHASE 2: Users Reporting Delays
============================================================

👤 User 1 (testuser1@test.com) reporting 5 delays:
  ✅ Delay 1: 312s (Trip: TRIP_1_0, Route: ROUTE_2, Stop: STOP_1)
  ✅ Delay 2: 285s (Trip: TRIP_1_1, Route: ROUTE_2, Stop: STOP_2)
  ...
```

### 2. Bash Version

The bash version uses `curl` for HTTP requests and can be useful in minimal environments.

**File:** `test_delays.sh`

**Usage:**

```bash
# Basic usage
./test_delays.sh

# Custom URL and number of users
./test_delays.sh http://localhost:8000 20 5
```

**Arguments:**

1. Base URL (default: http://localhost:8000)
2. Number of users (default: 20)
3. Delays per user (default: 5)

## How It Works

### Phase 1: User Creation

- Creates 20 test users with emails: `testuser1@test.com`, `testuser2@test.com`, etc.
- Each user's password is: `password{N}` (e.g., `password1`, `password2`, etc.)
- Extracts and stores the authentication token for each user

### Phase 2: Delay Reporting

- For each user, generates `N` delays from a normal distribution
  - Default distribution: μ=300 seconds (5 minutes), σ=60 seconds (1 minute)
  - This creates realistic delay patterns clustered around 5 minutes
- Each delay is reported with:
  - A unique trip, route, and stop ID
  - The planned arrival time set to `delay_seconds` in the past
  - The current time as the report time
  - This mimics real users reporting delays

## Example: Testing Query Delays

After running the script, you can test the aggregation endpoints:

```bash
# Get aggregate data by trip
curl -s http://localhost:8000/delays/aggregate/trip/TRIP_1_0 | jq

# Get aggregate data by route
curl -s http://localhost:8000/delays/aggregate/route/ROUTE_1 | jq

# Get aggregate data by stop
curl -s http://localhost:8000/delays/aggregate/stop/STOP_1 | jq
```

## Troubleshooting

### Connection Refused

- Ensure the backend server is running on the specified URL
- Check the BASE_URL parameter

### Authentication Failed

- Verify the token was created successfully during user creation
- Check server logs for any issues

### Python: ModuleNotFoundError: No module named 'requests'

- Install requests: `pip install requests`
- Or use the bash version with curl instead

## Data Cleanup

The test data persists in the database. To clean up:

```bash
# Option 1: Delete the database file (if using SQLite)
rm test.db

# Option 2: Use the database reset script (if available)
python database_reset.py
```

## Notes

- The script generates realistic delay patterns using normal distribution
- Each user is completely independent and can be verified separately
- The test data is useful for testing aggregation queries and statistics
- Modify the `--mean` and `--std` parameters to simulate different delay patterns
