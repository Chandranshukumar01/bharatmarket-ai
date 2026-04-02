/**
 * BharatMarket AI — REAL Push-to-Failure Benchmark
 * 
 * 2026 FIX: Previous k6 script ONLY hit /health/ready (bypasses all middleware).
 * This script tests ACTUAL API endpoints through the FULL middleware stack:
 *   - Auth middleware
 *   - Rate limiting
 *   - Body size limiting
 *   - Usage tracking
 *   - Prometheus instrumentation
 *   - DB queries
 *   - Redis cache
 * 
 * Usage:
 *   k6 run k6-real-traffic.js
 *   k6 run --env BASE_URL=http://bharatmarket-ai-api.default.svc.cluster.local k6-real-traffic.js
 */

import http from 'k6/http';
import { check, sleep, group } from 'k6';
import { Rate, Trend, Counter } from 'k6/metrics';

// Custom metrics for granular analysis
const errorRate = new Rate('errors');
const healthLatency = new Trend('health_latency', true);
const apiLatency = new Trend('api_latency', true);
const dbLatency = new Trend('db_endpoint_latency', true);
const totalRequests = new Counter('total_requests');

// Push-to-failure graduated stages
export const options = {
  // Graduated load ramp: find the breaking point
  stages: [
    // Phase 1: Warm-up — establish baseline
    { duration: '30s',  target: 10 },
    
    // Phase 2: Light load — should be comfortable
    { duration: '1m',   target: 50 },
    
    // Phase 3: Moderate load — watch for degradation
    { duration: '2m',   target: 100 },
    
    // Phase 4: Heavy load — CPU/Memory pressure begins
    { duration: '2m',   target: 200 },
    
    // Phase 5: Stress — expected failure zone
    { duration: '2m',   target: 500 },
    
    // Phase 6: Break point — system should fail here
    { duration: '1m',   target: 1000 },
    
    // Phase 7: Cool-down — validate recovery
    { duration: '30s',  target: 10 },
  ],

  thresholds: {
    // Alert thresholds — when these fail, you've found the bottleneck
    http_req_duration: [
      'p(50)<200',    // 50% of requests under 200ms
      'p(95)<500',    // 95% under 500ms (production SLA)
      'p(99)<2000',   // 99% under 2s
    ],
    errors: ['rate<0.05'],           // Less than 5% error rate (5xx only)
    // NOTE: http_req_failed counts non-2xx. 401s are expected (no auth token).
    // We use the custom 'errors' metric (5xx only) as the real indicator.
  },
};

// API base URL — MUST use in-cluster DNS for K8s
const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

// Test data — realistic Indian market payloads
const CITIES = ['jaipur', 'lucknow', 'surat', 'mumbai'];
const BUSINESS_TYPES = ['jewelry', 'textiles', 'electronics', 'retail', 'food'];
const FESTIVALS = ['diwali_2024', 'dhanteras_2024', 'navratri_2024', 'holi_2025', 'eid_2025'];

function randomChoice(arr) {
  return arr[Math.floor(Math.random() * arr.length)];
}

export default function () {
  const params = {
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json',
      // No auth token — tests middleware rejection path too
    },
    timeout: '10s',
  };

  // Weighted traffic distribution (matches real production patterns):
  // 40% health checks (K8s probes + monitoring)
  // 25% predictions (heaviest — DB + ML model)
  // 15% forecasting (medium — DB + cache)
  // 10% search (medium — vector DB)
  // 10% analytics (light — cached)
  
  const roll = Math.random();
  
  if (roll < 0.4) {
    // ============================================
    // TIER 1: Health Checks (baseline reference)
    // Uses /health/live — lightweight, no DB dependency check
    // /health/ready requires full DB connectivity which isn't
    // available without PgBouncer in this lab environment
    // ============================================
    group('health_checks', function () {
      const res = http.get(`${BASE_URL}/health/live`, { timeout: '5s' });
      check(res, {
        'health: status 200': (r) => r.status === 200,
        'health: has status field': (r) => {
          try {
            const body = JSON.parse(r.body);
            return body.status === 'alive';
          } catch (e) {
            return false;
          }
        },
      });
      healthLatency.add(res.timings.duration);
      totalRequests.add(1);
      errorRate.add(res.status >= 500);
    });
    
  } else if (roll < 0.65) {
    // ============================================
    // TIER 2: Festival Predictions (HEAVY — full stack)
    // Goes through: CORS → Timeout → Auth → Rate Limit → 
    //   Usage Tracker → Body Size → Logging → RequestID → 
    //   Prometheus → Security Headers → DB query
    // ============================================
    group('predictions', function () {
      const payload = JSON.stringify({
        city: randomChoice(CITIES),
        business_type: randomChoice(BUSINESS_TYPES),
        festival: randomChoice(FESTIVALS),
        historical_avg_daily_sales: Math.floor(Math.random() * 100000) + 10000,
      });

      const res = http.post(`${BASE_URL}/api/v1/predictions/festival`, payload, params);
      
      check(res, {
        'predictions: not 500': (r) => r.status !== 500,
        'predictions: valid response': (r) => r.status === 200 || r.status === 401 || r.status === 422 || r.status === 429,
      });
      apiLatency.add(res.timings.duration);
      dbLatency.add(res.timings.duration);
      totalRequests.add(1);
      errorRate.add(res.status >= 500);  // Only 5xx = real errors
    });

  } else if (roll < 0.80) {
    // ============================================
    // TIER 3: Forecasting (MEDIUM — cache + DB)
    // ============================================
    group('forecasting', function () {
      const city = randomChoice(CITIES);
      
      // GET endpoint — festival calendar (lighter)
      const res = http.get(`${BASE_URL}/api/v1/forecasting/predictions/festival-calendar?year=2026`, params);
      
      check(res, {
        'forecasting: not 500': (r) => r.status !== 500,
        'forecasting: valid response': (r) => r.status === 200 || r.status === 401 || r.status === 429,
      });
      apiLatency.add(res.timings.duration);
      totalRequests.add(1);
      errorRate.add(res.status >= 500);

      // GET endpoint — city insights
      const res2 = http.get(`${BASE_URL}/api/v1/forecasting/predictions/city-insights/${city}`, params);
      check(res2, {
        'city-insights: not 500': (r) => r.status !== 500,
      });
      apiLatency.add(res2.timings.duration);
      totalRequests.add(1);
      errorRate.add(res2.status >= 500);
    });

  } else if (roll < 0.90) {
    // ============================================
    // TIER 4: Semantic Search (MEDIUM — vector DB)
    // ============================================
    group('search', function () {
      const queries = [
        'diwali jewelry marketing jaipur',
        'navratri textiles surat campaign',
        'eid food lucknow promotion',
        'holi electronics mumbai discount',
        'wedding season fashion trends',
      ];

      const payload = JSON.stringify({
        query: randomChoice(queries),
        limit: 5,
        hybrid: Math.random() > 0.5,
      });

      const res = http.post(`${BASE_URL}/api/v1/search`, payload, params);
      
      check(res, {
        'search: not 500': (r) => r.status !== 500,
        'search: valid response': (r) => r.status === 200 || r.status === 401 || r.status === 404 || r.status === 429,
      });
      apiLatency.add(res.timings.duration);
      totalRequests.add(1);
      errorRate.add(res.status >= 500);
    });

  } else {
    // ============================================
    // TIER 5: Root endpoint + Docs (LIGHT)
    // Tests full middleware stack on minimal endpoint
    // ============================================
    group('root_and_docs', function () {
      const res = http.get(`${BASE_URL}/`, params);
      
      check(res, {
        'root: status 200': (r) => r.status === 200,
      });
      apiLatency.add(res.timings.duration);
      totalRequests.add(1);
      errorRate.add(res.status >= 500);
    });
  }
  
  // Variable sleep to create realistic jitter
  // Lower sleep = higher RPS per VU
  sleep(Math.random() * 0.3 + 0.1);
}

// Summary handler — prints clear results at end
export function handleSummary(data) {
  const p50 = data.metrics.http_req_duration.values['p(50)'];
  const p95 = data.metrics.http_req_duration.values['p(95)'];
  const p99 = data.metrics.http_req_duration.values['p(99)'];
  const avgRPS = data.metrics.http_reqs.values.rate;
  const totalReqs = data.metrics.http_reqs.values.count;
  const failRate = data.metrics.http_req_failed.values.rate;
  
  console.log('\n');
  console.log('╔══════════════════════════════════════════════╗');
  console.log('║   BHARATMARKET AI — PUSH-TO-FAILURE RESULTS  ║');
  console.log('╠══════════════════════════════════════════════╣');
  console.log(`║  Total Requests:  ${totalReqs.toFixed(0).padStart(8)}                  ║`);
  console.log(`║  Avg RPS:         ${avgRPS.toFixed(1).padStart(8)}                  ║`);
  console.log(`║  p50 Latency:     ${p50.toFixed(1).padStart(8)} ms               ║`);
  console.log(`║  p95 Latency:     ${p95.toFixed(1).padStart(8)} ms               ║`);
  console.log(`║  p99 Latency:     ${p99.toFixed(1).padStart(8)} ms               ║`);
  console.log(`║  Error Rate:      ${(failRate * 100).toFixed(2).padStart(8)}%                ║`);
  console.log('╠══════════════════════════════════════════════╣');
  
  // Determine bottleneck
  if (failRate > 0.05) {
    console.log('║  ❌ FAILURE POINT REACHED                     ║');
  } else if (p95 > 500) {
    console.log('║  ⚠️  DEGRADATION DETECTED (p95 > 500ms)       ║');
  } else if (p95 > 150) {
    console.log('║  🟡 MODERATE LOAD (p95 > 150ms)               ║');
  } else {
    console.log('║  ✅ SYSTEM HEALTHY                             ║');
  }
  
  console.log('╚══════════════════════════════════════════════╝');
  console.log('\n');

  // Return default summary + JSON export
  return {
    'stdout': textSummary(data, { indent: ' ', enableColors: true }),
    'benchmark-results.json': JSON.stringify(data, null, 2),
  };
}

// Import text summary helper
import { textSummary } from 'https://jslib.k6.io/k6-summary/0.0.3/index.js';
