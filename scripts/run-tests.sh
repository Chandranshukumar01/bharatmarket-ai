#!/bin/bash
# Test Runner Script - BharatMarket AI
# Usage: ./scripts/run-tests.sh [unit|integration|slow|all|help]

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Python command
PYTHON="py -3.12"

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}  BharatMarket AI Test Runner${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""

# Function to run unit tests
run_unit_tests() {
    echo -e "${GREEN}Running Unit Tests (Fast)...${NC}"
    echo "Excluding: e2e, integration, load, chaos tests"
    echo ""
    
    $PYTHON -m pytest tests/ \
        --ignore=tests/e2e \
        --ignore=tests/integration \
        --ignore=tests/load \
        --ignore=tests/chaos \
        -q --tb=short
    
    echo ""
    echo -e "${GREEN}✓ Unit tests complete${NC}"
}

# Function to run integration tests
run_integration_tests() {
    echo -e "${YELLOW}Running Integration Tests...${NC}"
    echo "Requires: PostgreSQL, Redis (if available)"
    echo ""
    
    # Check if PostgreSQL is available
    if command -v psql &> /dev/null; then
        echo "PostgreSQL client found"
    else
        echo -e "${YELLOW}Warning: PostgreSQL client not found. Tests may fail.${NC}"
    fi
    
    $PYTHON -m pytest -m integration -v --tb=short || true
    
    echo ""
    echo -e "${YELLOW}✓ Integration tests complete (some may have failed)${NC}"
}

# Function to run slow tests
run_slow_tests() {
    echo -e "${YELLOW}Running Slow Tests...${NC}"
    echo "This may take 5-10 minutes"
    echo ""
    
    $PYTHON -m pytest -m slow --run-slow -v --tb=short || true
    
    echo ""
    echo -e "${YELLOW}✓ Slow tests complete${NC}"
}

# Function to run architecture tests
run_architecture_tests() {
    echo -e "${BLUE}Running Architecture Tests...${NC}"
    echo "Checking: Singleton patterns, fire-and-forget, global state"
    echo ""
    
    $PYTHON -m pytest tests/architecture/ -v --tb=short || true
    
    echo ""
    echo -e "${BLUE}✓ Architecture audit complete${NC}"
}

# Function to run all tests
run_all_tests() {
    echo -e "${GREEN}Running All Tests...${NC}"
    echo "This includes unit, integration, and slow tests"
    echo ""
    
    run_unit_tests
    run_integration_tests
    run_slow_tests
    
    echo ""
    echo -e "${GREEN}✓ All test suites complete${NC}"
}

# Function to show help
show_help() {
    echo "Usage: ./scripts/run-tests.sh [COMMAND]"
    echo ""
    echo "Commands:"
    echo "  unit          Run fast unit tests (default, ~60s)"
    echo "  integration   Run integration tests with real services (~5min)"
    echo "  slow          Run slow/timing-dependent tests (~10min)"
    echo "  architecture  Run architecture pattern tests"
    echo "  all           Run all test suites"
    echo "  help          Show this help message"
    echo ""
    echo "Examples:"
    echo "  ./scripts/run-tests.sh              # Run unit tests"
    echo "  ./scripts/run-tests.sh unit         # Run unit tests"
    echo "  ./scripts/run-tests.sh integration  # Run integration tests"
    echo "  ./scripts/run-tests.sh all          # Run everything"
    echo ""
    echo "Environment Variables:"
    echo "  TEST_DB_URL      PostgreSQL connection string for integration tests"
    echo "  USE_TESTCONTAINERS  Set to 'true' to use testcontainers (optional)"
}

# Main script logic
case "${1:-unit}" in
    unit)
        run_unit_tests
        ;;
    integration)
        run_integration_tests
        ;;
    slow)
        run_slow_tests
        ;;
    architecture)
        run_architecture_tests
        ;;
    all)
        run_all_tests
        ;;
    help|--help|-h)
        show_help
        ;;
    *)
        echo -e "${RED}Unknown command: $1${NC}"
        echo ""
        show_help
        exit 1
        ;;
esac
