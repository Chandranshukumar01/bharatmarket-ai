#!/bin/bash
# =============================================================================
# Test Utility Scripts for BharatMarket AI
# =============================================================================
# Collection of useful test commands with optimizations applied
# Source this file: source scripts/test-commands.sh
# =============================================================================

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# =============================================================================
# Quick Test Commands
# =============================================================================

# Run only affected tests (smart selection)
alias test-smart='python -m pytest tests/unit/ --smart-selection -v --tb=short'

# Run critical tests only (fastest)
alias test-critical='python -m pytest tests/unit/ --critical-only -v --tb=short'

# Run fast tests only (exclude slow/integration)
alias test-fast='python -m pytest tests/unit/ --fast-only -v --tb=short'

# Run with parallel execution
alias test-parallel='python -m pytest tests/unit/ -n auto -v --tb=short'

# Combined: smart selection + parallel
alias test-optimal='python -m pytest tests/unit/ --smart-selection -n auto -v --tb=short'

# =============================================================================
# Incremental Testing Commands
# =============================================================================

# Run with incremental testing (skip cached passing tests)
alias test-incremental='python -m pytest tests/unit/ --incremental -v --tb=short'

# Clear test cache
alias test-clear-cache='python -m pytest tests/unit/ --test-cache-clear'

# Show cached results
alias test-show-cache='python -m pytest tests/unit/ --show-test-cache'

# =============================================================================
# Impact Analysis Commands
# =============================================================================

# Generate impact analysis report
alias test-impact='python -m pytest tests/unit/ --impact-analysis -v'

# Show only critical tests
alias test-critical-list='python -m pytest tests/unit/ --show-critical --collect-only'

# Generate metrics report
alias test-metrics='python -m pytest tests/unit/ --test-metrics --metrics-report --save-metrics'

# =============================================================================
# Full Suite Commands
# =============================================================================

# Run full unit test suite
alias test-full='python -m pytest tests/unit/ -v --tb=short --cov=backend'

# Run with coverage
alias test-coverage='python -m pytest tests/unit/ --cov=backend --cov-report=term-missing --cov-fail-under=80'

# Run integration tests
alias test-integration='python -m pytest tests/integration/ -v --tb=short -m integration'

# Run all tests (full validation)
alias test-all='python -m pytest tests/ -v --tb=short --cov=backend --cov-fail-under=80'

# =============================================================================
# Debugging Commands
# =============================================================================

# Run with verbose output and fail fast
alias test-debug='python -m pytest tests/unit/ -vvv -x --tb=long'

# Run specific test file
alias test-file='python -m pytest -v --tb=short'

# Run specific test function
alias test-single='python -m pytest -v --tb=long -k'

# Run with random order (detect isolation issues)
alias test-random='python -m pytest tests/unit/ --random-order -v'

# Run last failures only
alias test-last-failed='python -m pytest tests/unit/ --lf -v'

# Run failures first
alias test-failed-first='python -m pytest tests/unit/ --ff -v'

# =============================================================================
# Performance Commands
# =============================================================================

# Find slowest tests
alias test-slow='python -m pytest tests/unit/ --durations=10 -v'

# Run with benchmark
alias test-benchmark='python -m pytest tests/unit/ --benchmark-only -v'

# Profile test execution
alias test-profile='python -m pytest tests/unit/ --profile -v'

# =============================================================================
# Marker-Based Commands
# =============================================================================

# Run critical tests by marker
alias test-m-critical='python -m pytest tests/unit/ -m critical -v'

# Run unit tests only
alias test-m-unit='python -m pytest tests/unit/ -m unit -v'

# Run integration tests
alias test-m-integration='python -m pytest tests/unit/ -m integration -v'

# Run slow tests
alias test-m-slow='python -m pytest tests/unit/ -m slow -v'

# Exclude slow tests
alias test-no-slow='python -m pytest tests/unit/ -m "not slow" -v'

# =============================================================================
# CI/CD Simulation Commands
# =============================================================================

# Simulate PR validation (what CI runs)
alias test-ci='python -m pytest tests/unit/ --smart-selection -n auto --timeout=60 -x'

# Simulate full CI run
alias test-ci-full='python -m pytest tests/ --cov=backend --cov-fail-under=80 -v --tb=short'

# Quick smoke test
alias test-smoke='python -m pytest tests/unit/ -m smoke -v --tb=short'

# =============================================================================
# Utility Functions
# =============================================================================

# Function to run tests for a specific module
test-module() {
    if [ -z "$1" ]; then
        echo -e "${RED}Error: Please provide a module name${NC}"
        echo "Usage: test-module <module_name>"
        echo "Example: test-module prediction_service"
        return 1
    fi
    
    local module=$1
    echo -e "${BLUE}Running tests for module: $module${NC}"
    python -m pytest tests/unit/test_${module}.py -v --tb=short
}

# Function to run tests with specific marker
test-marked() {
    if [ -z "$1" ]; then
        echo -e "${RED}Error: Please provide a marker${NC}"
        echo "Usage: test-marked <marker>"
        echo "Example: test-marked critical"
        return 1
    fi
    
    local marker=$1
    echo -e "${BLUE}Running tests with marker: $marker${NC}"
    python -m pytest tests/unit/ -m $marker -v --tb=short
}

# Function to run tests matching pattern
test-pattern() {
    if [ -z "$1" ]; then
        echo -e "${RED}Error: Please provide a pattern${NC}"
        echo "Usage: test-pattern <pattern>"
        echo "Example: test-pattern 'test_prediction'"
        return 1
    fi
    
    local pattern=$1
    echo -e "${BLUE}Running tests matching pattern: $pattern${NC}"
    python -m pytest tests/unit/ -k "$pattern" -v --tb=short
}

# Function to show test count
test-count() {
    echo -e "${BLUE}Counting tests...${NC}"
    echo -e "${GREEN}Total unit tests:${NC}"
    python -m pytest tests/unit/ --collect-only -q 2>/dev/null | tail -1
    
    echo -e "${GREEN}Total integration tests:${NC}"
    python -m pytest tests/integration/ --collect-only -q 2>/dev/null | tail -1
    
    echo -e "${GREEN}Tests by marker:${NC}"
    for marker in critical unit integration slow fast; do
        count=$(python -m pytest tests/unit/ -m $marker --collect-only -q 2>/dev/null | tail -1 | grep -o '[0-9]*' | head -1)
        echo "  $marker: ${count:-0}"
    done
}

# Function to clean test artifacts
test-clean() {
    echo -e "${YELLOW}Cleaning test artifacts...${NC}"
    rm -rf .pytest_cache/
    rm -rf .coverage
    rm -rf htmlcov/
    rm -rf .benchmarks/
    find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null
    find . -type f -name "*.pyc" -delete 2>/dev/null
    echo -e "${GREEN}Test artifacts cleaned!${NC}"
}

# Function to show help
test-help() {
    echo -e "${GREEN}Test Utility Commands for BharatMarket AI${NC}"
    echo ""
    echo -e "${YELLOW}Quick Commands:${NC}"
    echo "  test-smart        - Run affected tests only (recommended)"
    echo "  test-critical     - Run critical tests only (fastest)"
    echo "  test-fast         - Run fast tests only"
    echo "  test-parallel     - Run with parallel execution"
    echo "  test-optimal      - Smart selection + parallel (best)"
    echo ""
    echo -e "${YELLOW}Incremental Testing:${NC}"
    echo "  test-incremental  - Skip unchanged passing tests"
    echo "  test-clear-cache  - Clear test cache"
    echo "  test-show-cache   - Show cached results"
    echo ""
    echo -e "${YELLOW}Analysis Commands:${NC}"
    echo "  test-impact       - Generate impact analysis"
    echo "  test-metrics      - Generate metrics report"
    echo "  test-slow         - Find slowest tests"
    echo ""
    echo -e "${YELLOW}Full Suite:${NC}"
    echo "  test-full         - Run full unit test suite"
    echo "  test-coverage     - Run with coverage report"
    echo "  test-all          - Run all tests"
    echo ""
    echo -e "${YELLOW}Debugging:${NC}"
    echo "  test-debug        - Verbose output with fail fast"
    echo "  test-random       - Random order (detect isolation)"
    echo "  test-last-failed  - Run last failures only"
    echo ""
    echo -e "${YELLOW}Functions:${NC}"
    echo "  test-module <name>     - Run tests for specific module"
    echo "  test-marked <marker>   - Run tests with specific marker"
    echo "  test-pattern <pattern> - Run tests matching pattern"
    echo "  test-count             - Show test counts"
    echo "  test-clean             - Clean test artifacts"
    echo "  test-help              - Show this help"
    echo ""
    echo -e "${BLUE}For detailed documentation, see:${NC}"
    echo "  docs/TEST_EXECUTION_OPTIMIZATION.md"
    echo "  tests/README_TEST_OPTIMIZATION.md"
}

# =============================================================================
# Welcome Message
# =============================================================================

echo -e "${GREEN}Test Utility Scripts Loaded!${NC}"
echo -e "Type ${YELLOW}test-help${NC} for available commands"
