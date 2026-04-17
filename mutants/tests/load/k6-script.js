/*
 * K6 load testing script for API performance validation.
 *
 * Run with: k6 run tests/load/k6-script.js
 *
 * Target: 10,000 RPS across 6 pods
 */

import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate, Trend } from 'k6/metrics';

// Custom metrics
const errorRate = new Rate('errors');
const latencyTrend = new Trend('latency');

// Test configuration
export const options = {
  stages: [
    // Ramp up
    { duration: '2m', target: 100 },   // Ramp to 100 users
    { duration: '5m', target: 1000 },   // Ramp to 1000 users
    { duration: '5m', target: 2000 },   // Ramp to 2000 users (10k RPS target)
    // Sustain
    { duration: '10m', target: 2000 },  // Hold at 2000 users
    // Ramp down
    { duration: '5m', target: 500 },    // Ramp down
    { duration: '2m', target: 0 },     // Cool down
  ],
  thresholds: {
    http_req_duration: ['p(95)<500'],    // 95% of requests < 500ms
    http_req_failed: ['rate<0.01'],      // Error rate < 1%
    errors: ['rate<0.01'],
  },
};

const BASE_URL = __ENV.API_URL || 'https://api.bharatmarket.ai';
const API_KEY = __ENV.API_KEY || '';

const headers = {
  'Content-Type': 'application/json',
};

if (API_KEY) {
  headers['X-API-Key'] = API_KEY;
}

// Test scenarios
export function healthCheck() {
  const response = http.get(`${BASE_URL}/health/ready`, { headers });
  
  const success = check(response, {
    'health check status is 200': (r) => r.status === 200,
    'health check response time < 100ms': (r) => r.timings.duration < 100,
  });
  
  errorRate.add(!success);
  latencyTrend.add(response.timings.duration);
  
  sleep(1);
}

export function debugEcho() {
  const response = http.get(`${BASE_URL}/debug/echo`, { headers });
  
  const success = check(response, {
    'echo status is 200': (r) => r.status === 200,
    'echo response time < 50ms': (r) => r.timings.duration < 50,
  });
  
  errorRate.add(!success);
  latencyTrend.add(response.timings.duration);
  
  sleep(1);
}

export function campaignGeneration() {
  const payload = JSON.stringify({
    city: 'jaipur',
    business_type: 'jewelry',
    festival: 'diwali_2024',
    budget: 25000,
    languages: ['hindi'],
  });
  
  const response = http.post(
    `${BASE_URL}/api/v1/campaigns/generate`,
    payload,
    { headers }
  );
  
  const success = check(response, {
    'campaign generation status is 200': (r) => r.status === 200,
    'campaign generation time < 5000ms': (r) => r.timings.duration < 5000,
  });
  
  errorRate.add(!success);
  latencyTrend.add(response.timings.duration);
  
  sleep(5); // Longer sleep for slow endpoint
}

export function analyticsOverview() {
  const response = http.get(
    `${BASE_URL}/api/v1/analytics/metrics/overview`,
    { headers }
  );
  
  const success = check(response, {
    'analytics status is 200': (r) => r.status === 200,
    'analytics time < 200ms': (r) => r.timings.duration < 200,
  });
  
  errorRate.add(!success);
  latencyTrend.add(response.timings.duration);
  
  sleep(1);
}

// Default function runs when no scenarios defined
export default function() {
  // Weighted mix of requests
  const rand = Math.random();
  
  if (rand < 0.5) {
    // 50% health checks
    healthCheck();
  } else if (rand < 0.8) {
    // 30% debug echo
    debugEcho();
  } else if (rand < 0.95) {
    // 15% analytics
    analyticsOverview();
  } else {
    // 5% campaign generation
    campaignGeneration();
  }
}

// Setup function
export function setup() {
  console.log(`Starting load test against: ${BASE_URL}`);
  console.log(`Target: 10,000 RPS`);
  
  // Verify health before starting
  const response = http.get(`${BASE_URL}/health/ready`);
  if (response.status !== 200) {
    throw new Error('API health check failed before test start');
  }
  
  return { startTime: Date.now() };
}

// Teardown function
export function teardown(data) {
  const duration = (Date.now() - data.startTime) / 1000 / 60;
  console.log(`Load test completed in ${duration.toFixed(2)} minutes`);
}
