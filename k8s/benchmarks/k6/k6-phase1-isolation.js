/**
 * Phase 1: Latency Floor Isolation
 * 3 tests to measure exact cost of each layer
 */
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Trend, Counter, Rate } from 'k6/metrics';
import { textSummary } from 'https://jslib.k6.io/k6-summary/0.0.3/index.js';

const echoLatency = new Trend('echo_latency', true);
const dbLatency = new Trend('db_ping_latency', true);
const fullLatency = new Trend('full_latency', true);
const totalRequests = new Counter('total_requests');
const errorRate = new Rate('errors');

// 100 VUs for 60s — focused isolation tests
export const options = {
  scenarios: {
    // Test 1: No DB — pure FastAPI + ORJSON
    echo_test: {
      executor: 'constant-vus',
      vus: 100,
      duration: '60s',
      exec: 'echoTest',
      tags: { test: 'echo' },
    },
    // Test 2: DB only — SELECT 1
    db_ping_test: {
      executor: 'constant-vus',
      vus: 100,
      duration: '60s',
      exec: 'dbPingTest',
      startTime: '70s', // Sequential to avoid interference
      tags: { test: 'db_ping' },
    },
    // Test 3: Full stack — DB + Redis + logic
    full_test: {
      executor: 'constant-vus',
      vus: 100,
      duration: '60s',
      exec: 'fullTest',
      startTime: '140s',
      tags: { test: 'full' },
    },
  },
  thresholds: {
    'echo_latency': ['p(95)<50'],      // Should be <50ms
    'db_ping_latency': ['p(95)<100'],  // Should be <100ms
    'full_latency': ['p(95)<200'],      // Should be <200ms
    'errors': ['rate<0.01'],           // <1% errors
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

export function echoTest() {
  const res = http.get(`${BASE_URL}/debug/echo`, { timeout: '5s' });
  check(res, {
    'echo: status 200': (r) => r.status === 200,
    'echo: has msg': (r) => {
      try {
        return r.json('msg') === 'ok';
      } catch (e) {
        return false;
      }
    },
  });
  echoLatency.add(res.timings.duration);
  totalRequests.add(1);
  errorRate.add(res.status >= 500);
  sleep(0.01); // 10ms think time
}

export function dbPingTest() {
  const res = http.get(`${BASE_URL}/debug/db-ping`, { timeout: '5s' });
  check(res, {
    'db-ping: status 200': (r) => r.status === 200,
    'db-ping: has result': (r) => {
      try {
        return r.json('result') === 1;
      } catch (e) {
        return false;
      }
    },
  });
  dbLatency.add(res.timings.duration);
  totalRequests.add(1);
  errorRate.add(res.status >= 500);
  sleep(0.01);
}

export function fullTest() {
  const res = http.get(`${BASE_URL}/debug/full`, { timeout: '10s' });
  check(res, {
    'full: status 200': (r) => r.status === 200,
    'full: has data': (r) => {
      try {
        const body = r.json();
        return body.data && body.data.city !== undefined;
      } catch (e) {
        return false;
      }
    },
  });
  fullLatency.add(res.timings.duration);
  totalRequests.add(1);
  errorRate.add(res.status >= 500);
  sleep(0.01);
}

export function handleSummary(data) {
  const echoP95 = data.metrics.echo_latency?.values?.['p(95)'] || 0;
  const dbP95 = data.metrics.db_ping_latency?.values?.['p(95)'] || 0;
  const fullP95 = data.metrics.full_latency?.values?.['p(95)'] || 0;
  const echoRPS = data.metrics.echo_latency?.values?.rate || 0;
  const dbRPS = data.metrics.db_ping_latency?.values?.rate || 0;
  const fullRPS = data.metrics.full_latency?.values?.rate || 0;
  const errorPct = (data.metrics.errors?.values?.rate || 0) * 100;

  console.log('\n╔════════════════════════════════════════════════════════════╗');
  console.log('║        PHASE 1: LATENCY FLOOR ISOLATION RESULTS            ║');
  console.log('╠════════════════════════════════════════════════════════════╣');
  console.log(`║  Test 1 (Echo - No DB):                                ║`);
  console.log(`║    p95 Latency: ${echoP95.toFixed(2).padStart(8)}ms                            ║`);
  console.log(`║    RPS:          ${echoRPS.toFixed(1).padStart(8)}                            ║`);
  console.log(`║                                                            ║`);
  console.log(`║  Test 2 (DB Ping):                                     ║`);
  console.log(`║    p95 Latency: ${dbP95.toFixed(2).padStart(8)}ms                            ║`);
  console.log(`║    RPS:          ${dbRPS.toFixed(1).padStart(8)}                            ║`);
  console.log(`║    DB Overhead:  ${(dbP95 - echoP95).toFixed(2).padStart(8)}ms                            ║`);
  console.log(`║                                                            ║`);
  console.log(`║  Test 3 (Full Stack):                                  ║`);
  console.log(`║    p95 Latency: ${fullP95.toFixed(2).padStart(8)}ms                            ║`);
  console.log(`║    RPS:          ${fullRPS.toFixed(1).padStart(8)}                            ║`);
  console.log(`║    Stack Tax:    ${(fullP95 - dbP95).toFixed(2).padStart(8)}ms                            ║`);
  console.log(`║                                                            ║`);
  console.log(`║  Error Rate:     ${errorPct.toFixed(2).padStart(8)}%                           ║`);
  console.log('╠════════════════════════════════════════════════════════════╣');

  // Bottleneck diagnosis
  let diagnosis = '';
  if (echoP95 > 50) {
    diagnosis = 'CASE B: Event loop / Python overhead (echo >50ms)';
  } else if ((dbP95 - echoP95) > 50) {
    diagnosis = 'CASE A: DB is the bottleneck (DB overhead >50ms)';
  } else if ((fullP95 - dbP95) > 100) {
    diagnosis = 'CASE C: Stack/Redis/Business logic overhead';
  } else {
    diagnosis = 'UNKNOWN: Check metrics';
  }

  console.log(`║  DIAGNOSIS: ${diagnosis.padStart(45)} ║`);
  console.log('╚════════════════════════════════════════════════════════════╝\n');

  return {
    'stdout': textSummary(data, { indent: ' ', enableColors: true }),
    'phase1-results.json': JSON.stringify(data, null, 2),
  };
}
