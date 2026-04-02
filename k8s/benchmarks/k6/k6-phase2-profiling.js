/**
 * Phase 2: Layer Profiling
 * Measure Pydantic, Redis, and Middleware overhead
 */
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Trend, Counter, Rate } from 'k6/metrics';
import { textSummary } from 'https://jslib.k6.io/k6-summary/0.0.3/index.js';

const rawLatency = new Trend('raw_latency', true);
const echoLatency = new Trend('echo_latency', true);
const redisLatency = new Trend('redis_ping_latency', true);
const healthLatency = new Trend('health_latency', true);
const totalRequests = new Counter('total_requests');
const errorRate = new Rate('errors');

// 100 VUs for 60s per test
export const options = {
  scenarios: {
    // Test 1: Raw Starlette (no Pydantic)
    raw_test: {
      executor: 'constant-vus',
      vus: 100,
      duration: '60s',
      exec: 'rawTest',
      tags: { test: 'raw' },
    },
    // Test 2: FastAPI + Pydantic
    echo_test: {
      executor: 'constant-vus',
      vus: 100,
      duration: '60s',
      exec: 'echoTest',
      startTime: '70s',
      tags: { test: 'echo' },
    },
    // Test 3: Redis roundtrip
    redis_test: {
      executor: 'constant-vus',
      vus: 100,
      duration: '60s',
      exec: 'redisTest',
      startTime: '140s',
      tags: { test: 'redis' },
    },
    // Test 4: Full stack with middleware
    health_test: {
      executor: 'constant-vus',
      vus: 100,
      duration: '60s',
      exec: 'healthTest',
      startTime: '210s',
      tags: { test: 'health' },
    },
  },
  thresholds: {
    'raw_latency': ['p(95)<20'],
    'echo_latency': ['p(95)<30'],
    'redis_ping_latency': ['p(95)<50'],
    'health_latency': ['p(95)<100'],
    'errors': ['rate<0.01'],
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

export function rawTest() {
  const res = http.get(`${BASE_URL}/debug/raw`, { timeout: '5s' });
  check(res, {
    'raw: status 200': (r) => r.status === 200,
    'raw: has msg': (r) => r.json('msg') === 'ok',
  });
  rawLatency.add(res.timings.duration);
  totalRequests.add(1);
  errorRate.add(res.status >= 500);
  sleep(0.01);
}

export function echoTest() {
  const res = http.get(`${BASE_URL}/debug/echo`, { timeout: '5s' });
  check(res, {
    'echo: status 200': (r) => r.status === 200,
    'echo: has msg': (r) => r.json('msg') === 'ok',
  });
  echoLatency.add(res.timings.duration);
  totalRequests.add(1);
  errorRate.add(res.status >= 500);
  sleep(0.01);
}

export function redisTest() {
  const res = http.get(`${BASE_URL}/debug/redis-ping`, { timeout: '5s' });
  check(res, {
    'redis: status 200': (r) => r.status === 200,
    'redis: ok': (r) => r.json('redis') === 'ok',
  });
  redisLatency.add(res.timings.duration);
  totalRequests.add(1);
  errorRate.add(res.status >= 500);
  sleep(0.01);
}

export function healthTest() {
  const res = http.get(`${BASE_URL}/api/v1/health/ready`, { timeout: '5s' });
  check(res, {
    'health: status 200': (r) => r.status === 200,
    'health: has status': (r) => r.json('status') !== undefined,
  });
  healthLatency.add(res.timings.duration);
  totalRequests.add(1);
  errorRate.add(res.status >= 500);
  sleep(0.01);
}

export function handleSummary(data) {
  const rawP95 = data.metrics.raw_latency?.values?.['p(95)'] || 0;
  const echoP95 = data.metrics.echo_latency?.values?.['p(95)'] || 0;
  const redisP95 = data.metrics.redis_ping_latency?.values?.['p(95)'] || 0;
  const healthP95 = data.metrics.health_latency?.values?.['p(95)'] || 0;
  
  const rawRPS = data.metrics.raw_latency?.values?.rate || 0;
  const echoRPS = data.metrics.echo_latency?.values?.rate || 0;
  const redisRPS = data.metrics.redis_ping_latency?.values?.rate || 0;
  const healthRPS = data.metrics.health_latency?.values?.rate || 0;
  
  const pydanticTax = ((echoP95 - rawP95) / rawP95 * 100).toFixed(1);
  const redisCost = (redisP95 - echoP95).toFixed(1);
  const middlewareCost = (healthP95 - echoP95).toFixed(1);
  
  console.log('\n╔════════════════════════════════════════════════════════════╗');
  console.log('║        PHASE 2: LAYER PROFILING RESULTS                    ║');
  console.log('╠════════════════════════════════════════════════════════════╣');
  console.log(`║  Test 1 (Raw Starlette - No Pydantic):                 ║`);
  console.log(`║    p95 Latency: ${rawP95.toFixed(2).padStart(6)}ms    RPS: ${rawRPS.toFixed(1).padStart(6)}          ║`);
  console.log(`║                                                            ║`);
  console.log(`║  Test 2 (FastAPI + Pydantic):                          ║`);
  console.log(`║    p95 Latency: ${echoP95.toFixed(2).padStart(6)}ms    RPS: ${echoRPS.toFixed(1).padStart(6)}          ║`);
  console.log(`║    Pydantic Tax: ${pydanticTax.padStart(5)}% overhead                    ║`);
  console.log(`║                                                            ║`);
  console.log(`║  Test 3 (Redis Roundtrip):                             ║`);
  console.log(`║    p95 Latency: ${redisP95.toFixed(2).padStart(6)}ms    RPS: ${redisRPS.toFixed(1).padStart(6)}          ║`);
  console.log(`║    Redis Cost:  ${redisCost.padStart(6)}ms                           ║`);
  console.log(`║                                                            ║`);
  console.log(`║  Test 4 (Full Stack + Middleware):                     ║`);
  console.log(`║    p95 Latency: ${healthP95.toFixed(2).padStart(6)}ms    RPS: ${healthRPS.toFixed(1).padStart(6)}          ║`);
  console.log(`║    Middleware:  ${middlewareCost.padStart(6)}ms                           ║`);
  console.log('╚════════════════════════════════════════════════════════════╝\n');

  return {
    'stdout': textSummary(data, { indent: ' ', enableColors: true }),
    'phase2-results.json': JSON.stringify(data, null, 2),
  };
}
