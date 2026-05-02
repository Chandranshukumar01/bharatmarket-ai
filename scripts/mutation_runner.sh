#!/bin/bash
# Direct mutation testing for validators

cd /app

# Create minimal pytest.ini without conftest
export PYTHONPATH=/app

# Run only validators test with minimal plugins
python -m pytest tests/unit/test_validators_industrial.py -v --tb=short --timeout=60 -p no:conftest -x 2>&1
