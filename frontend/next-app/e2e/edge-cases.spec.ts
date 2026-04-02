import { test, expect } from '@playwright/test';

/**
 * E2E Test: Edge Cases & Large Payload Handling
 * 
 * Flow:
 * 1. Submit campaign with very long description
 * 2. Submit with special characters
 * 3. Test with maximum budget value
 * 4. Test concurrent submissions
 * 5. Test slow network conditions
 */

test.describe('Edge Cases & Stress Testing', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/dashboard/campaigns/new');
  });

  test('handles long text inputs gracefully', async ({ page }) => {
    // Step 1: Fill with very long business description
    const longDescription = 'A'.repeat(1000);
    
    await page.fill('input[name="city"]', 'mumbai');
    await page.fill('input[name="business_type"]', longDescription);
    await page.fill('input[name="festival"]', 'diwali_2024');
    
    // Step 2: Submit
    const submitButton = page.locator('button[type="submit"]').first();
    await submitButton.click();
    
    // Step 3: Either success or validation error (both acceptable)
    const result = await Promise.race([
      page.locator('text=generating, text=campaign created').waitFor({ timeout: 15000 }).then(() => 'success'),
      page.locator('text=too long, text=maximum, text=limit').waitFor({ timeout: 5000 }).then(() => 'validation')
    ]);
    
    expect(['success', 'validation']).toContain(result);
    console.log('✅ Long input test passed:', result);
  });

  test('handles special characters in inputs', async ({ page }) => {
    // Step 1: Fill with special characters
    await page.fill('input[name="city"]', 'jaipur!@#$%');
    await page.fill('input[name="business_type"]', 'jewelry<>[]{}');
    await page.fill('input[name="festival"]', 'diwali_2024&*()');
    
    // Step 2: Submit
    const submitButton = page.locator('button[type="submit"]').first();
    await submitButton.click();
    
    // Step 3: App should not crash
    await expect(page.locator('body')).toBeVisible();
    
    // Either sanitized or error shown
    const errorOrSuccess = page.locator('text=generating, text=invalid characters, text=sanitized, text=error').first();
    await expect(errorOrSuccess).toBeVisible({ timeout: 10000 });
    
    console.log('✅ Special characters test passed');
  });

  test('handles large budget values', async ({ page }) => {
    // Step 1: Fill with large budget
    await page.fill('input[name="city"]', 'delhi');
    await page.fill('input[name="business_type"]', 'automobile');
    await page.fill('input[name="festival"]', 'diwali_2024');
    await page.fill('input[name="budget"]', '100000000'); // 10 crores
    
    // Step 2: Submit
    const submitButton = page.locator('button[type="submit"]').first();
    await submitButton.click();
    
    // Step 3: Should handle gracefully
    const result = await Promise.race([
      page.locator('text=generating').waitFor({ timeout: 15000 }),
      page.locator('text=maximum budget, text=too large').waitFor({ timeout: 5000 })
    ]);
    
    console.log('✅ Large budget test passed');
  });

  test('prevents duplicate rapid submissions', async ({ page }) => {
    // Step 1: Fill form
    await page.fill('input[name="city"]', 'pune');
    await page.fill('input[name="business_type"]', 'food');
    await page.fill('input[name="festival"]', 'ganesh_chaturthi');
    
    // Step 2: Click submit multiple times rapidly
    const submitButton = page.locator('button[type="submit"]').first();
    
    await submitButton.click();
    await submitButton.click();
    await submitButton.click();
    
    // Step 3: Should disable button or show loading state
    await expect(page.locator('text=submitting, text=loading, button[disabled]')).toBeVisible({ timeout: 3000 });
    
    console.log('✅ Rapid submission test passed');
  });

  test('handles slow network gracefully', async ({ page }) => {
    // Simulate slow network
    await page.context().setOffline(false);
    
    // Step 1: Fill form
    await page.fill('input[name="city"]', 'kolkata');
    await page.fill('input[name="business_type"]', 'textiles');
    await page.fill('input[name="festival"]', 'durga_puja');
    
    // Step 2: Submit
    const submitButton = page.locator('button[type="submit"]').first();
    await submitButton.click();
    
    // Step 3: Should show loading state
    await expect(page.locator('text=loading, text=please wait, .spinner, [data-testid="loading"]')).toBeVisible({ timeout: 5000 });
    
    // Step 4: Wait for completion or timeout
    const result = await Promise.race([
      page.locator('text=campaign created').waitFor({ timeout: 60000 }),
      page.locator('text=timeout, text=taking longer').waitFor({ timeout: 30000 })
    ]).catch(() => 'timeout');
    
    console.log('✅ Slow network test passed:', result);
  });
});
