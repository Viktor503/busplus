#!/bin/bash

# Script to create 20 users and have them report delays with normal distribution
# Usage: ./test_delays.sh [base_url] [num_users] [num_delays_per_user]

set -e

# Configuration
BASE_URL="${1:-http://localhost:8000}"
NUM_USERS="${2:-20}"
NUM_DELAYS_PER_USER="${3:-5}"

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${BLUE}Starting test: Creating $NUM_USERS users, each reporting $NUM_DELAYS_PER_USER delays${NC}"
echo -e "${BLUE}Base URL: $BASE_URL${NC}\n"

# Create a temporary file to store user tokens
TOKENS_FILE=$(mktemp)
trap "rm -f $TOKENS_FILE" EXIT

# Function to create a user and get their token
create_user() {
    local user_num=$1
    local email="testuser${user_num}@test.com"
    local password="password${user_num}"
    
    echo -e "${BLUE}Creating user $user_num: $email${NC}"
    
    response=$(curl -s -X POST "$BASE_URL/register" \
        -H "Content-Type: application/json" \
        -d "{
            \"email\": \"$email\",
            \"password\": \"$password\"
        }")
    
    token=$(echo "$response" | grep -o '"access_token":"[^"]*"' | cut -d'"' -f4)
    
    if [ -z "$token" ]; then
        echo -e "${RED}Failed to create user $user_num${NC}"
        echo "Response: $response"
        return 1
    fi
    
    echo "$token" >> "$TOKENS_FILE"
    echo -e "${GREEN}✓ User created: $email${NC}"
    echo ""
}

# Function to generate delays using Python and normal distribution
generate_delays_python() {
    python3 << 'PYTHON_EOF'
import json
import sys
import random
from datetime import datetime, timedelta

num_delays = int(sys.argv[1])
mean_delay = int(sys.argv[2])  # in seconds
std_dev = int(sys.argv[3])     # in seconds

random.seed()
delays = []
for _ in range(num_delays):
    delay = int(random.gauss(mean_delay, std_dev))
    delays.append(delay)

print(json.dumps(delays))
PYTHON_EOF
}

# Function to report a delay
report_delay() {
    local token=$1
    local delay_seconds=$2
    local trip_id=$3
    local route_id=$4
    local stop_id=$5
    
    # Calculate planned_arrival time (delay seconds in the past)
    local current_time=$(date -u -Iseconds)
    local planned_arrival=$(date -u -d "$delay_seconds seconds ago" -Iseconds)
    
    response=$(curl -s -X POST "$BASE_URL/delays/report-with-time" \
        -H "Content-Type: application/json" \
        -H "Authorization: Bearer $token" \
        -d "{
            \"trip_id\": \"$trip_id\",
            \"route_id\": \"$route_id\",
            \"stop_id\": \"$stop_id\",
            \"planned_arrival\": \"$planned_arrival\",
            \"current_time\": \"$current_time\"
        }")
    
    # Check if response contains an error
    if echo "$response" | grep -q '"detail"'; then
        echo -e "${RED}✗ Failed to report delay${NC}"
        echo "Response: $response"
        return 1
    fi
    
    echo -e "${GREEN}✓ Delay reported: $delay_seconds seconds${NC}"
    return 0
}

# Main execution
echo -e "${BLUE}=== Phase 1: Creating Users ===${NC}\n"

for i in $(seq 1 $NUM_USERS); do
    create_user $i
done

echo -e "${BLUE}=== Phase 2: Users Reporting Delays ===${NC}\n"

# Read tokens and have each user report delays
line_num=0
while IFS= read -r token; do
    user_num=$((line_num + 1))
    echo -e "${BLUE}User $user_num reporting $NUM_DELAYS_PER_USER delays:${NC}"
    
    # Generate delays with normal distribution
    # Mean = 300 seconds (5 minutes), StdDev = 60 seconds (1 minute)
    delays=$(generate_delays_python $NUM_DELAYS_PER_USER 300 60)
    
    # Parse and report each delay
    delay_index=0
    while IFS= read -r delay; do
        # Use different combinations of trip/route/stop for variety
        trip_id="TRIP_${user_num}_${delay_index}"
        route_id="ROUTE_$((user_num % 5 + 1))"
        stop_id="STOP_$((delay_index % 10 + 1))"
        
        report_delay "$token" "$delay" "$trip_id" "$route_id" "$stop_id"
        delay_index=$((delay_index + 1))
    done < <(echo "$delays" | python3 -c "import sys, json; print('\n'.join(map(str, json.load(sys.stdin))))")
    
    echo ""
    line_num=$((line_num + 1))
done < "$TOKENS_FILE"

echo -e "${GREEN}=== Test Complete ===${NC}"
echo -e "${GREEN}✓ Created $NUM_USERS users${NC}"
echo -e "${GREEN}✓ Each user reported $NUM_DELAYS_PER_USER delays${NC}"
echo -e "${GREEN}✓ Total delays reported: $((NUM_USERS * NUM_DELAYS_PER_USER))${NC}"
