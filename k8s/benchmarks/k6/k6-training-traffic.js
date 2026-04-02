import http from 'k6/http';
import { check, sleep } from 'k6';

// The AI Model requires diverse data to learn the optimal policy boundaries.
// If it only ever sees "steady state" traffic, it won't learn what to do during spikes.
// This training harness generates targeted stress patterns to fill the Q-table.

export const options = {
  discardResponseBodies: true,
  scenarios: {
    // Pattern 1: The Gradual Morning Ramp
    // Teaches the statistical forecasting layer (ARIMA/Holt-Winters)
    gradual_ramp: {
      executor: 'ramping-vus',
      startVUs: 10,
      stages: [
        { duration: '3m', target: 200 },
        { duration: '2m', target: 50 },
      ],
      startTime: '0s',
    },
    
    // Pattern 2: The "Black Friday" Flash Spike
    // Teaches the RL layer how to handle catastrophic sudden load (OOM/Throttling)
    flash_spike: {
      executor: 'ramping-vus',
      startVUs: 50,
      stages: [
        { duration: '10s', target: 800 }, // Massive immediate spike
        { duration: '2m', target: 800 },  // Sustained pressure
        { duration: '30s', target: 20 },
      ],
      startTime: '6m',
    },
    
    // Pattern 3: Rolling Waves
    // Teaches the AI to gracefully scale up and down without oscillation
    periodic_waves: {
      executor: 'ramping-vus',
      startVUs: 20,
      stages: [
        { duration: '1m', target: 300 },
        { duration: '1m', target: 20 },
        { duration: '1m', target: 300 },
        { duration: '1m', target: 20 },
        { duration: '1m', target: 300 },
        { duration: '1m', target: 20 },
      ],
      startTime: '9m',
    }
  }
};

export default function () {
  // Use the BASE_URL environment variable, defaulting to local port-forwarded API
  const baseUrl = __ENV.BASE_URL || 'http://localhost:8000';
  
  // Hit a heavy endpoint if available, otherwise just health check to generate RPS
  const res = http.get(`${baseUrl}/health/ready`);
  
  check(res, {
    'status is 200': (r) => r.status === 200,
  });
  
  // Variable sleep to create slight jitter in RPS
  sleep(Math.random() * 0.5);
}
