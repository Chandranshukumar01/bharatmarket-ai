"""Performance regression gate script - Week 3 Day 2 Implementation.

Validates that p95 latency stays below threshold.
Parses Locust CSV results and fails CI if performance degraded.

Usage:
    python scripts/check_p95.py results_stats.csv --max-p95=3000
"""

import argparse
import csv
import sys
from pathlib import Path
from typing import Dict, List


def parse_locust_stats(csv_path: str) -> Dict[str, List[float]]:
    """Parse Locust stats CSV and extract response times by endpoint."""
    endpoint_times = {}
    
    with open(csv_path, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Locust CSV columns: Type, Name, Request Count, Failure Count, ...
            endpoint = row.get('Name', 'unknown')
            
            # Extract various latency percentiles
            stats = {
                'request_count': int(row.get('Request Count', 0)),
                'failure_count': int(row.get('Failure Count', 0)),
                'avg_response_time': float(row.get('Average Response Time', 0)),
                'min_response_time': float(row.get('Min Response Time', 0)),
                'max_response_time': float(row.get('Max Response Time', 0)),
                'p50': float(row.get('50%', 0)),
                'p66': float(row.get('66%', 0)),
                'p75': float(row.get('75%', 0)),
                'p80': float(row.get('80%', 0)),
                'p90': float(row.get('90%', 0)),
                'p95': float(row.get('95%', 0)),
                'p99': float(row.get('99%', 0)),
                'p999': float(row.get('99.9%', 0)),
            }
            
            endpoint_times[endpoint] = stats
    
    return endpoint_times


def check_p95_latency(stats: Dict, max_p95_ms: float) -> Dict:
    """Check if p95 latency is below threshold for all endpoints."""
    violations = []
    
    for endpoint, metrics in stats.items():
        p95 = metrics.get('p95', 0)
        
        if p95 > max_p95_ms:
            violations.append({
                'endpoint': endpoint,
                'p95': p95,
                'threshold': max_p95_ms,
                'excess': p95 - max_p95_ms,
            })
    
    if violations:
        return {
            'passed': False,
            'violations': violations,
            'message': f"❌ {len(violations)} endpoint(s) exceed p95 threshold of {max_p95_ms}ms",
        }
    
    return {
        'passed': True,
        'violations': [],
        'message': f"✅ All endpoints p95 ≤ {max_p95_ms}ms",
    }


def check_error_rate(stats: Dict, max_error_rate: float = 0.01) -> Dict:
    """Check if error rate is below threshold."""
    violations = []
    
    for endpoint, metrics in stats.items():
        request_count = metrics.get('request_count', 0)
        failure_count = metrics.get('failure_count', 0)
        
        if request_count > 0:
            error_rate = failure_count / request_count
            
            if error_rate > max_error_rate:
                violations.append({
                    'endpoint': endpoint,
                    'error_rate': error_rate,
                    'threshold': max_error_rate,
                    'failures': failure_count,
                    'requests': request_count,
                })
    
    if violations:
        return {
            'passed': False,
            'violations': violations,
            'message': f"❌ {len(violations)} endpoint(s) exceed error rate of {max_error_rate:.1%}",
        }
    
    return {
        'passed': True,
        'violations': [],
        'message': f"✅ All endpoints error rate ≤ {max_error_rate:.1%}",
    }


def check_rps(stats: Dict, min_rps: float = 0) -> Dict:
    """Check if requests per second meets minimum."""
    total_requests = sum(m.get('request_count', 0) for m in stats.values())
    
    # Assume 60 second test duration for RPS calculation
    test_duration = 60
    rps = total_requests / test_duration
    
    if rps < min_rps:
        return {
            'passed': False,
            'rps': rps,
            'min_required': min_rps,
            'message': f"❌ RPS {rps:.1f} below minimum {min_rps:.1f}",
        }
    
    return {
        'passed': True,
        'rps': rps,
        'min_required': min_rps,
        'message': f"✅ RPS {rps:.1f} meets minimum {min_rps:.1f}",
    }


def print_report(stats: Dict, p95_result: Dict, error_result: Dict, rps_result: Dict):
    """Print formatted performance report."""
    print(f"\n{'='*70}")
    print(f"PERFORMANCE REGRESSION GATE REPORT")
    print(f"{'='*70}\n")
    
    print("Endpoint Performance:")
    print(f"{'Endpoint':<40} {'p50':>8} {'p95':>8} {'p99':>8} {'Errors':>8}")
    print("-" * 70)
    
    for endpoint, metrics in sorted(stats.items()):
        p50 = metrics.get('p50', 0)
        p95 = metrics.get('p95', 0)
        p99 = metrics.get('p99', 0)
        
        request_count = metrics.get('request_count', 0)
        failure_count = metrics.get('failure_count', 0)
        error_pct = (failure_count / request_count * 100) if request_count > 0 else 0
        
        # Truncate long endpoint names
        display_endpoint = endpoint[:38] + ".." if len(endpoint) > 40 else endpoint
        
        print(f"{display_endpoint:<40} {p50:>7.0f}ms {p95:>7.0f}ms {p99:>7.0f}ms {error_pct:>7.1f}%")
    
    print(f"\n{'='*70}")
    print("Gate Results:")
    print(f"{'='*70}")
    print(f"p95 Latency:  {p95_result['message']}")
    print(f"Error Rate:   {error_result['message']}")
    print(f"Throughput:   {rps_result['message']}")
    print(f"{'='*70}\n")


def main():
    parser = argparse.ArgumentParser(
        description="Check performance regression from Locust CSV results"
    )
    parser.add_argument(
        "csv_file",
        type=str,
        help="Path to Locust stats CSV file",
    )
    parser.add_argument(
        "--max-p95",
        type=float,
        default=3000.0,
        help="Maximum allowed p95 latency in ms (default: 3000)",
    )
    parser.add_argument(
        "--max-error-rate",
        type=float,
        default=0.01,
        help="Maximum allowed error rate (default: 0.01 = 1%)",
    )
    parser.add_argument(
        "--min-rps",
        type=float,
        default=0.0,
        help="Minimum required RPS (default: 0)",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print detailed output",
    )
    
    args = parser.parse_args()
    
    # Check if file exists
    if not Path(args.csv_file).exists():
        print(f"❌ CSV file not found: {args.csv_file}")
        print("Run locust first: locust -f tests/load/locustfile_advanced.py --csv=results")
        sys.exit(1)
    
    # Parse stats
    try:
        stats = parse_locust_stats(args.csv_file)
    except Exception as e:
        print(f"❌ Error parsing CSV: {e}")
        sys.exit(1)
    
    if not stats:
        print("❌ No endpoints found in CSV")
        sys.exit(1)
    
    # Run checks
    p95_result = check_p95_latency(stats, args.max_p95)
    error_result = check_error_rate(stats, args.max_error_rate)
    rps_result = check_rps(stats, args.min_rps)
    
    # Print report
    if args.verbose:
        print_report(stats, p95_result, error_result, rps_result)
    else:
        print(p95_result['message'])
        print(error_result['message'])
        print(rps_result['message'])
    
    # Determine exit code
    all_passed = (
        p95_result['passed'] and 
        error_result['passed'] and 
        rps_result['passed']
    )
    
    if all_passed:
        print("\n✅ Performance regression gate: PASSED")
        sys.exit(0)
    else:
        print("\n❌ Performance regression gate: FAILED")
        
        if not p95_result['passed']:
            print("\nLatency violations:")
            for v in p95_result['violations']:
                print(f"  - {v['endpoint']}: p95={v['p95']:.0f}ms (threshold={v['threshold']:.0f}ms, excess={v['excess']:.0f}ms)")
        
        if not error_result['passed']:
            print("\nError rate violations:")
            for v in error_result['violations']:
                print(f"  - {v['endpoint']}: {v['error_rate']:.2%} errors ({v['failures']}/{v['requests']})")
        
        sys.exit(1)


if __name__ == "__main__":
    main()
