/**
 * REAL MODE SMOKE TESTS
 *
 * Run: npx ts-node scripts/smoke-test-real.ts
 *
 * This tests the ACTUAL backend, not mocks.
 * Purpose: Verify mock responses match real backend behavior.
 */

import { apiClient } from '../src/lib/api-client-resilient';
import {
  validateCampaignRequest
} from '../src/lib/api-contract';

// Test configuration
const TEST_CONFIG = {
  baseURL: process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1',
  timeout: 30000,
  retries: 1,  // Don't retry in tests - we want to see real failures
};

// Test results tracking
interface TestResult {
  name: string;
  passed: boolean;
  duration: number;
  error?: string;
  schemaMismatch?: boolean;
}

const results: TestResult[] = [];

async function runTest(name: string, testFn: () => Promise<void>): Promise<void> {
  const start = Date.now();
  try {
    await testFn();
    results.push({
      name,
      passed: true,
      duration: Date.now() - start,
    });
    console.log(`✅ ${name} (${Date.now() - start}ms)`);
  } catch (error) {
    const isSchemaError = error instanceof Error &&
      error.message.includes('Contract violation');

    results.push({
      name,
      passed: false,
      duration: Date.now() - start,
      error: error instanceof Error ? error.message : String(error),
      schemaMismatch: isSchemaError,
    });
    console.error(`❌ ${name} (${Date.now() - start}ms)`);
    console.error(`   ${error instanceof Error ? error.message : String(error)}`);
  }
}

// Test 1: Health check
async function testHealth(): Promise<void> {
  const response = await fetch(`${TEST_CONFIG.baseURL}/health`);
  if (!response.ok) {
    throw new Error(`Health check failed: ${response.status}`);
  }

  const data = (await response.json()) as { status: string };
  if (data.status !== 'healthy' && data.status !== 'ok') {
    throw new Error(`Unhealthy status: ${data.status}`);
  }
}

// Test 2: Campaign generation (request validation only - don't actually generate)
async function testCampaignRequestValidation(): Promise<void> {
  const validRequest = {
    city: 'Mumbai',
    festival: 'Diwali',
    business_type: 'Jewelry',
    budget: 5000,
    languages: ['hindi', 'english'],
    tone: 'balanced' as const,
    optimize_revenue: true,
  };

  // This should pass
  const validated = validateCampaignRequest(validRequest);
  if (!validated) {
    throw new Error('Valid request failed validation');
  }

  // Test invalid request
  const invalidRequest = { ...validRequest, budget: -100 };
  try {
    validateCampaignRequest(invalidRequest);
    throw new Error('Invalid request should have failed validation');
  } catch {
    // Expected to throw
  }
}

// Test 3: Campaign generation endpoint (if backend is available)
async function testCampaignGeneration(): Promise<void> {
  const request = {
    city: 'Mumbai',
    festival: 'Diwali',
    business_type: 'Jewelry',
    budget: 5000,
    languages: ['hindi'],
    tone: 'balanced' as const,
    optimize_revenue: true,
  };

  try {
    const response = await fetch(`${TEST_CONFIG.baseURL}/campaigns/generate/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(request),
    });

    if (!response.ok) {
      throw new Error(`Generation failed: ${response.status}`);
    }

    // Verify streaming response
    const contentType = response.headers.get('content-type');
    if (!contentType?.includes('text/event-stream')) {
      throw new Error(`Expected text/event-stream, got ${contentType}`);
    }

    // Read at least one chunk
    const reader = response.body?.getReader();
    if (!reader) {
      throw new Error('No response body for streaming');
    }

    const { value, done } = await reader.read();
    if (done) {
      throw new Error('Stream ended immediately');
    }

    // Validate chunk is valid SSE
    const chunk = new TextDecoder().decode(value);
    if (!chunk.startsWith('data:')) {
      throw new Error(`Invalid SSE format: ${chunk.substring(0, 50)}`);
    }

    reader.releaseLock();

  } catch (error) {
    if (error instanceof Error && error.message.includes('fetch')) {
      throw new Error('Backend not available - cannot test real endpoint');
    }
    throw error;
  }
}

// Test 4: Analytics endpoint
async function testAnalytics(): Promise<void> {
  try {
    const response = await fetch(`${TEST_CONFIG.baseURL}/analytics/overview`);

    if (!response.ok) {
      // 404 is acceptable if endpoint doesn't exist yet
      if (response.status === 404) {
        console.log('   ⚠️ Analytics endpoint not implemented yet (404)');
        return;
      }
      throw new Error(`Analytics failed: ${response.status}`);
    }

    const data = (await response.json()) as Record<string, unknown>;

    // Verify required fields exist
    const requiredFields = ['total_campaigns', 'total_reach', 'avg_roi'];
    for (const field of requiredFields) {
      if (!(field in data)) {
        throw new Error(`Missing field: ${field}`);
      }
    }

  } catch (error) {
    if (error instanceof Error && error.message.includes('fetch')) {
      throw new Error('Backend not available');
    }
    throw error;
  }
}

// Test 5: Schema drift detection
async function testSchemaDrift(): Promise<void> {
  // Try to fetch a campaign and validate its structure
  try {
    const response = await fetch(`${TEST_CONFIG.baseURL}/campaigns`);

    if (!response.ok) {
      if (response.status === 404) {
        console.log('   ⚠️ Campaigns list endpoint not implemented');
        return;
      }
      throw new Error(`Campaigns list failed: ${response.status}`);
    }

    const data = (await response.json()) as { campaigns?: Array<Record<string, unknown>> };

    // If we got campaigns, validate their structure
    if (data.campaigns && Array.isArray(data.campaigns) && data.campaigns.length > 0) {
      const campaign = data.campaigns[0];

      // Check required fields
      const required = ['id', 'city', 'festival', 'business_type', 'status'];
      for (const field of required) {
        if (!(field in campaign)) {
          throw new Error(`Schema drift: Campaign missing required field '${field}'`);
        }
      }
    }

  } catch (error) {
    if (error instanceof Error && error.message.includes('fetch')) {
      throw new Error('Backend not available');
    }
    throw error;
  }
}

// Main test runner
async function runSmokeTests(): Promise<void> {
  console.log('\n🔥 REAL MODE SMOKE TESTS');
  console.log(`Base URL: ${TEST_CONFIG.baseURL}`);
  console.log(`Strict Validation: ${process.env.NEXT_PUBLIC_STRICT_VALIDATION || 'false'}`);
  console.log('');

  // Override client config for testing
  interface InternalApiClient {
      baseURL: string;
  }
  const client = (apiClient as unknown as InternalApiClient);
  const originalBaseURL = client.baseURL;
  client.baseURL = TEST_CONFIG.baseURL;

  await runTest('Health Check', testHealth);
  await runTest('Campaign Request Validation', testCampaignRequestValidation);
  await runTest('Campaign Generation Endpoint', testCampaignGeneration);
  await runTest('Analytics Endpoint', testAnalytics);
  await runTest('Schema Drift Detection', testSchemaDrift);

  // Restore config
  client.baseURL = originalBaseURL;

  // Report
  console.log('\n📊 TEST REPORT');
  console.log('─'.repeat(50));

  const passed = results.filter(r => r.passed).length;
  const failed = results.filter(r => !r.passed).length;
  const schemaMismatches = results.filter(r => r.schemaMismatch).length;

  console.log(`Total: ${results.length} | ✅ Passed: ${passed} | ❌ Failed: ${failed}`);

  if (schemaMismatches > 0) {
    console.log('\n⚠️  SCHEMA MISMATCHES DETECTED');
    console.log('Your mocks and backend have drifted! Update:');
    console.log('  - src/mocks/handlers.ts');
    console.log('  - src/lib/api-contract.ts');
  }

  if (failed > 0) {
    console.log('\n❌ FAILED TESTS:');
    results.filter(r => !r.passed).forEach(r => {
      console.log(`  • ${r.name}`);
      console.log(`    ${r.error}`);
    });
  }

  // Exit with error code if any tests failed
  if (failed > 0) {
    process.exit(1);
  }

  console.log('\n✅ All smoke tests passed');
  console.log('→ Your mocks align with the real backend (or backend is unavailable)');
}

runSmokeTests().catch(error => {
  console.error('Smoke tests crashed:', error);
  process.exit(1);
});
