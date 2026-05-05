import http from 'k6/http';
import { check, sleep } from 'k6';

// Advanced load testing script implementing spike, burst, and sustained load.
// Also includes strict pass/fail thresholds for "cloud-ready" validation.

export const options = {
  scenarios: {
    // 1. Spike Test: 0 to 100 instantly
    spike: {
      executor: 'ramping-arrival-rate',
      startRate: 0,
      timeUnit: '1s',
      preAllocatedVUs: 100,
      maxVUs: 200,
      stages: [
        { target: 100, duration: '10s' }, // Instant spike
        { target: 100, duration: '30s' }, // Hold spike
        { target: 0, duration: '10s' },   // Cool down
      ],
    },
    // 2. Burst Traffic: Random bursts of high traffic
    burst: {
      executor: 'constant-arrival-rate',
      rate: 50,
      timeUnit: '1s',
      duration: '1m',
      preAllocatedVUs: 50,
      maxVUs: 100,
      startTime: '1m', // Starts after spike test
    },
    // 3. Sustained Load: 1 hour (Set to 5m for local quick validation, change to 1h for full test)
    sustained: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
        { target: 50, duration: '1m' }, // Ramp up
        { target: 50, duration: '5m' }, // Hold for 5 mins (change to 1h for real test)
        { target: 0, duration: '1m' },  // Ramp down
      ],
      startTime: '2m', // Starts after burst test
    },
  },
  thresholds: {
    // Failure thresholds (Turn observation into validation)
    'http_req_failed': ['rate<0.01'], // Less than 1% errors
    'http_req_duration': ['p(95)<1000', 'p(99)<2000'], // p95 under 1s, p99 under 2s
  },
};

export default function () {
  // Endpoints to test
  const BASE_URL = 'http://localhost:8000';
  const festivals = ['diwali', 'navratri', 'eid', 'christmas', 'holi'];
  const cities = ['jaipur', 'lucknow', 'surat', 'mumbai'];
  const business_types = ['jewelry', 'textiles', 'electronics'];

  // 1. Hit Health (10% of traffic)
  if (Math.random() < 0.1) {
    const res = http.get(`${BASE_URL}/api/v1/health/`);
    check(res, { 'health status is 200': (r) => r.status === 200 });
  } else {
    // 2. Hit Prediction (90% of traffic)
    const payload = JSON.stringify({
      city: cities[Math.floor(Math.random() * cities.length)],
      festival: festivals[Math.floor(Math.random() * festivals.length)],
      business_type: business_types[Math.floor(Math.random() * business_types.length)],
      historical_avg_daily_sales: Math.floor(Math.random() * 100000) + 10000,
    });

    const params = {
      headers: { 'Content-Type': 'application/json' },
    };

    const res = http.post(`${BASE_URL}/api/v1/predictions/festival`, payload, params);

    check(res, {
      'prediction status is 200': (r) => r.status === 200,
      'has prediction field': (r) => r.json('prediction') !== undefined,
    });
  }

  // Random sleep between 0.5s and 1.5s
  sleep(0.5 + Math.random());
}
