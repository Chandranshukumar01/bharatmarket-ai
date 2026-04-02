/**
 * Phase 3: Horizontal Scaling Tests
 * Measure throughput at 2, 4, 6 pod replicas
 */
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Trend, Counter, Rate } from 'k6/metrics';
import { textSummary } from 'https://jslib.k6.io/k6-summary/0.0.3/index.js';

const latency = new Trend('request_latency', true);
const totalRequests = new Counter('total_requests');
const errorRate = new Rate('errors');

// Graduated load: 100 → 500 → 1000 VUs
export const options = {
  stages: [
    { duration: '30s', target: 100 },   // Warmup
    { duration: '60s', target: 500 },   // Normal load
    { duration: '60s', target: 1000 },  // Peak load
    { duration: '30s', target: 0 },    // Cooldown
  ],
  thresholds: {
    'request_latency': ['p(95)<100'],
    'errors': ['rate<0.01'],
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

export default function () {
  const res = http.get(`${BASE_URL}/debug/echo`, { timeout: '10s' });
  check(res, {
    'status is 200': (r) => r.status === 200,
    'has msg': (r) => r.json('msg') === 'ok',
  });
  latency.add(res.timings.duration);
  totalRequests.add(1);
  errorRate.add(res.status >= 500);
  sleep(0.01);
}

export function handleSummary(data) {
  const p95 = data.metrics.request_latency?.values?.['p(95)'] || 0;
  const rps = data.metrics.request_latency?.values?.rate || 0;
  const totalReqs = data.metrics.total_requests?.values?.count || 0;
  const errorPct = (data.metrics.errors?.values?.rate || 0) * 100;
  
  console.log('\n╔════════════════════════════════════════════════════════════╗');
  console.log('║        PHASE 3: HORIZONTAL SCALING RESULTS                 ║');
  console.log('╠════════════════════════════════════════════════════════════╣');
  console.log(`║  Pod Count: ${(__ENV.POD_COUNT || 'unknown').padStart(3)}                                          ║`);
  console.log(`║  p95 Latency: ${p95.toFixed(2).padStart(6)}ms                                   ║`);
  console.log(`║  Throughput: ${rps.toFixed(1).padStart(6)} RPS                                  ║`);
  console.log(`║  Total Requests: ${totalReqs.toString().padStart(6)}                              ║`);
  console.log(`║  Error Rate: ${errorPct.toFixed(2).padStart(6)}%                                ║`);
  console.log('╚════════════════════════════════════════════════════════════╝\n');

  return {
    'stdout': textSummary(data, { indent: ' ', enableColors: true }),
    [`phase3-${__ENV.POD_COUNT || 'X'}-pods.json`]: JSON.stringify(data, null, 2),
  };
}
