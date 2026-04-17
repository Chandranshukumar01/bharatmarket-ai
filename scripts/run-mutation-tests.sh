#!/bin/bash
# Mutation Testing Runner Script
# Usage: ./scripts/run-mutation-tests.sh [module]

set -e

MODULE=${1:-validators}

echo "🧬 BharatMarket AI - Mutation Testing"
echo "======================================"
echo ""

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker first."
    exit 1
fi

case $MODULE in
    validators)
        echo "🎯 Testing: Domain Validators"
        docker-compose -f docker-compose.mutation.yml run --rm mutation-test
        ;;
    
    privacy)
        echo "🎯 Testing: Privacy Domain (Consent, Auth, Data Protection)"
        docker-compose -f docker-compose.mutation.yml run --rm mutation-privacy
        ;;
    
    prediction)
        echo "🎯 Testing: Prediction Service"
        docker-compose -f docker-compose.mutation.yml run --rm mutation-prediction
        ;;
    
    report)
        echo "📊 Generating HTML mutation report..."
        mkdir -p mutation-reports
        docker-compose -f docker-compose.mutation.yml run --rm mutation-report
        echo "✅ Report available at: mutation-reports/htmlcov/index.html"
        ;;
    
    quick)
        echo "⚡ Quick mutation check (first 50 mutants)..."
        docker-compose -f docker-compose.mutation.yml run --rm mutation-quick
        ;;
    
    all)
        echo "🧪 Running mutation tests on all critical modules..."
        echo ""
        
        echo "1/4 Validators..."
        docker-compose -f docker-compose.mutation.yml run --rm mutation-test || true
        
        echo ""
        echo "2/4 Privacy..."
        docker-compose -f docker-compose.mutation.yml run --rm mutation-privacy || true
        
        echo ""
        echo "3/4 Prediction..."
        docker-compose -f docker-compose.mutation.yml run --rm mutation-prediction || true
        
        echo ""
        echo "4/4 Generating report..."
        docker-compose -f docker-compose.mutation.yml run --rm mutation-report || true
        ;;
    
    *)
        echo "Usage: $0 [validators|privacy|prediction|report|quick|all]"
        echo ""
        echo "Examples:"
        echo "  $0 validators     # Test domain validators"
        echo "  $0 privacy        # Test privacy modules"
        echo "  $0 prediction     # Test prediction service"
        echo "  $0 quick          # Quick check (50 mutants)"
        echo "  $0 report         # Generate HTML report"
        echo "  $0 all            # Test everything"
        exit 1
        ;;
esac

echo ""
echo "✅ Mutation testing complete!"
