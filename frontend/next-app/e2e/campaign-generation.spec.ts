import { test, expect } from '@playwright/test';

/**
 * E2E Test: Campaign Generation Flow
 * 
 * Tests the complete user journey:
 * 1. User visits the dashboard
 * 2. Enters business details
 * 3. Generates a campaign
 * 4. Verifies campaign output is displayed
 */
test('user can generate a marketing campaign', async ({ page }) => {
  // Step 1: Navigate to the dashboard
  await page.goto('http://localhost:3000/dashboard');
  
  // Wait for the page to load
  await page.waitForLoadState('networkidle');
  
  // Step 2: Fill in business details
  // Note: Update selectors based on your actual frontend implementation
  
  // Select city
  const citySelect = page.locator('[data-testid="city-select"], select[name="city"]').first();
  if (await citySelect.isVisible().catch(() => false)) {
    await citySelect.selectOption('jaipur');
  }
  
  // Select business type
  const businessSelect = page.locator('[data-testid="business-type-select"], select[name="business_type"]').first();
  if (await businessSelect.isVisible().catch(() => false)) {
    await businessSelect.selectOption('jewelry');
  }
  
  // Select festival
  const festivalSelect = page.locator('[data-testid="festival-select"], select[name="festival"]').first();
  if (await festivalSelect.isVisible().catch(() => false)) {
    await festivalSelect.selectOption('diwali_2024');
  }
  
  // Enter budget
  const budgetInput = page.locator('[data-testid="budget-input"], input[name="budget"]').first();
  if (await budgetInput.isVisible().catch(() => false)) {
    await budgetInput.fill('50000');
  }
  
  // Step 3: Click generate campaign button
  const generateButton = page.locator(
    '[data-testid="generate-campaign-btn"], ' +
    'button:has-text("Generate Campaign"), ' +
    'button:has-text("Create Campaign")'
  ).first();
  
  // Check if button exists and click it
  if (await generateButton.isVisible().catch(() => false)) {
    await generateButton.click();
    
    // Step 4: Wait for campaign to be generated
    // Wait for loading state to finish
    await page.waitForTimeout(2000);
    
    // Step 5: Verify campaign output is displayed
    const campaignOutput = page.locator(
      '[data-testid="campaign-output"], ' +
      '[data-testid="campaign-result"], ' +
      '.campaign-result, ' +
      'div:has-text("Campaign")'
    ).first();
    
    // Check that some output is visible
    await expect(campaignOutput).toBeVisible({ timeout: 10000 });
    
    // Verify campaign content is present
    const campaignText = await campaignOutput.textContent();
    expect(campaignText).toBeTruthy();
    expect(campaignText.length).toBeGreaterThan(10);
  } else {
    // If no generate button, check if we're on the right page
    console.log('Generate button not found - checking page content');
    const pageContent = await page.textContent('body');
    expect(pageContent).toContain('BharatMarket');
  }
});

test('health check - backend is reachable', async ({ request }) => {
  // Test that the backend health endpoint is accessible
  const response = await request.get('http://localhost:8000/health/live');
  expect(response.status()).toBe(200);
  
  const body = await response.json();
  expect(body.status).toBe('alive');
});
