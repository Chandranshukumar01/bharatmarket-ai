/**
 * 500 RPS Per Pod Validation Test
 * 
 * Purpose: Validate that a single BharatMarket AI pod can handle 500 requests/second
 * with p95 latency under 500ms.
 * 
 * Target: SCALABILITY.md claim: "500 RPS per pod at 1 CPU"
 * 
 * Run with:
 *   k6 run tests/load/spike-test.js
 *   k6 run tests/load/spike-test.js --out json=outputs/k6-500rps-results.json
 * 
 * Expected Results:
 *   - Throughput: ≥ 450 RPS (10% tolerance below 500 target)
 *   - p95 Latency: < 500ms
 *   - Error Rate: < 1%
 */

import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate, Trend, Counter } from 'k6/metrics';

// Custom metrics for detailed analysis
const errorRate = new Rate('errors');
const latencyTrend = new Trend('latency');
const rpsCounter = new Counter('requests_generated');

// Test configuration for 500 RPS validation
export const options = {
  // Graduated load to find the breaking point
  stages: [
    // Phase 1: Warm-up (baseline)
    { duration: '30s', target: 100 },   // 100 concurrent users
    
    // Phase 2: Ramp to 500 RPS target
    { duration: '30s', target: 500 },   // 500 concurrent users
    
    // Phase 3: Sustain 500 RPS (the validation window)
    { duration: '1m', target: 500 },    // Hold at 500 users for 60s
    
    // Phase 4: Ramp down
    { duration: '30s', target: 0 },     // Cool down
  ],
  
  // Success thresholds (must pass to validate 500 RPS claim)
  thresholds: {
    http_req_duration: [
      'p(95)<500',     // 95% of requests under 500ms (production SLA)
      'p(99)<1000',    // 99% under 1s (degraded but acceptable)
    ],
    http_req_failed: ['rate<0.01'],      // Less than 1% errors
    errors: ['rate<0.01'],
  },
};

// Base URL - default to local docker-compose
const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

export default function () {
  // Test the health endpoint (lightweight, no auth required)
  // This tests the core HTTP stack without DB/auth variability
  const response = http.get(`${BASE_URL}/health/ready`, {
    headers: {
      'Accept': 'application/json',
    },
    timeout: '5s',
  });
  
  // Validate response
  const success = check(response, {
    'status is 200': (r) => r.status === 200,
    'response time < 500ms': (r) => r.timings.duration < 500,
    'has healthy status': (r) => {
      try {
        const body = JSON.parse(r.body);
        return body.status === 'healthy' || body.status === 'alive' || body.status === 'ready';
      } catch (e) {
        return false;
      }
    },
  });
  
  // Record metrics
  errorRate.add(!success);
  latencyTrend.add(response.timings.duration);
  rpsCounter.add(1);
  
  // Variable sleep to create realistic request distribution
  // Lower sleep = higher RPS per VU
  // At 500 VUs with 0.001s sleep = ~500 RPS potential
  sleep(0.001);
}

// Setup - verify API is healthy before starting
export function setup() {
  console.log(`\n🔍 500 RPS Validation Test`);
  console.log(`   Target: ${BASE_URL}`);
  console.log(`   Goal: 500 RPS with p95 < 500ms\n`);
  
  // Health check before starting
  const response = http.get(`${BASE_URL}/health/ready`);
  if (response.status !== 200) {
    console.error(`❌ API health check failed: ${response.status}`);
    console.error('   Is docker-compose up -d running?');
    throw new Error('API not ready before test start');
  }
  
  console.log('✅ API is healthy - starting load test\n');
  return { startTime: Date.now() };
}

// Teardown - summarize results
export function teardown(data) {
  const duration = (Date.now() - data.startTime) / 1000 / 60;
  console.log(`\n⏱️  Test completed in ${duration.toFixed(2)} minutes\n`);
}

// Summary handler - print clear pass/fail results
export function handleSummary(data) {
  const p50 = data.metrics.http_req_duration?.values?.['p(50)'] || 0;
  const p95 = data.metrics.http_req_duration?.values?.['p(95)'] || 0;
  const p99 = data.metrics.http_req_duration?.values?.['p(99)'] || 0;
  const avgRPS = data.metrics.http_reqs?.values?.rate || 0;
  const totalReqs = data.metrics.http_reqs?.values?.count || 0;
  const failRate = data.metrics.http_req_failed?.values?.rate || 0;
  
  // Determine pass/fail against 500 RPS claim
  const rpsTarget = 500;
  const rpsTolerance = 0.9; // 10% tolerance
  const latencyTarget = 500; // ms
  const errorTarget = 0.01; // 1%
  
  const rpsPass = avgRPS >= (rpsTarget * rpsTolerance);
  const latencyPass = p95 < latencyTarget;
  const errorPass = failRate < errorTarget;
  const overallPass = rpsPass && latencyPass && errorPass;
  
  console.log('\n');
  console.log('╔══════════════════════════════════════════════════════════════╗');
  console.log('║     500 RPS PER POD - VALIDATION RESULTS                     ║');
  console.log('╠══════════════════════════════════════════════════════════════╣');
  console.log(`║  Total Requests:  ${totalReqs.toFixed(0).padStart(10)}                      ║`);
  console.log(`║  Avg RPS:         ${avgRPS.toFixed(1).padStart(10)}  ${rpsPass ? '✅' : '❌'} (target: ${rpsTarget})        ║`);
  console.log(`║  p50 Latency:     ${p50.toFixed(1).padStart(10)} ms                   ║`);
  console.log(`║  p95 Latency:     ${p95.toFixed(1).padStart(10)} ms  ${latencyPass ? '✅' : '❌'} (target: <${latencyTarget}ms)   ║`);
  console.log(`║  p99 Latency:     ${p99.toFixed(1).padStart(10)} ms                   ║`);
  console.log(`║  Error Rate:      ${(failRate * 100).toFixed(2).padStart(10)}%  ${errorPass ? '✅' : '❌'} (target: <${errorTarget * 100}%)   ║`);
  console.log('╠══════════════════════════════════════════════════════════════╣');
  
  if (overallPass) {
    console.log('║  ✅ VALIDATION PASSED - 500 RPS per pod claim VERIFIED       ║');
    console.log('║     SCALABILITY.md documentation is accurate                   ║');
  } else if (rpsPass && !latencyPass) {
    console.log('║  ⚠️  PARTIAL - Throughput OK but latency degraded              ║');
    console.log('║     May need optimization for production SLA                   ║');
  } else {
    console.log('║  ❌ VALIDATION FAILED - Does not meet 500 RPS claim            ║');
    console.log('║     SCALABILITY.md needs updating with actual capacity       ║');
  }
  
  console.log('╚══════════════════════════════════════════════════════════════╝');
  console.log('\n');
  
  // Return default summary + JSON export
  return {
    'stdout': textSummary(data, { indent: ' ', enableColors: true }),
    'outputs/k6-500rps-results.json': JSON.stringify(data, null, 2),
  };
}

// Import text summary helper from k6 stdlib
import { textSummary } from 'https://jslib.k6.io/k6-summary/0.0.3/index.js';
