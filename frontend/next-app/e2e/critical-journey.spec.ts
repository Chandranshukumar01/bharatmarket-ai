import { test, expect } from '@playwright/test';

/**
 * E2E Test: Critical User Journey - Signup to First Campaign
 * 
 * Flow:
 * 1. Visit landing page
 * 2. Click "Get Started" 
 * 3. Complete Clerk signup (mock/test mode)
 * 4. Redirect to dashboard
 * 5. Create first campaign
 * 6. Verify campaign appears in history
 */

test.describe('Critical Journey: Signup to First Campaign', () => {
  test('user can sign up and create first campaign', async ({ page }) => {
    // Step 1: Visit landing page
    await page.goto('/');
    
    // Verify landing page loads
    await expect(page.locator('h1, h2')).toContainText(/BharatMarket AI|Stop Guessing/i);
    
    // Step 2: Click Get Started
    const getStartedButton = page.locator('button:has-text("Get Started"), a:has-text("Get Started")').first();
    await expect(getStartedButton).toBeVisible();
    await getStartedButton.click();
    
    // Step 3: Handle Clerk sign-in modal
    // Note: In test mode, we may need to bypass or mock Clerk
    try {
      await expect(page.locator('.cl-modal, [data-testid="cl-modal"]')).toBeVisible({ timeout: 5000 });
      
      // Fill in test credentials (requires test setup in Clerk)
      await page.fill('input[type="email"]', 'test@example.com');
      await page.fill('input[type="password"]', 'TestPassword123!');
      await page.click('button:has-text("Sign Up")');
      
      // Wait for sign-up to complete
      await page.waitForURL('**/dashboard', { timeout: 10000 });
    } catch (e) {
      // If Clerk modal doesn't appear, we might already be logged in or in dev mode
      console.log('Clerk modal not detected, continuing...');
    }
    
    // Step 4: Verify dashboard loads
    await expect(page).toHaveURL(/.*dashboard.*/);
    await expect(page.locator('text=Dashboard')).toBeVisible();
    
    // Step 5: Navigate to campaign creation
    const createCampaignButton = page.locator('button:has-text("Create Campaign"), a:has-text("Create Campaign"), button:has-text("Generate Campaign")').first();
    await createCampaignButton.click();
    
    // Step 6: Fill campaign form
    await page.fill('input[name="city"], input[placeholder*="city" i]', 'jaipur');
    await page.fill('input[name="business_type"], input[placeholder*="business" i]', 'jewelry');
    await page.fill('input[name="festival"], input[placeholder*="festival" i]', 'diwali_2024');
    
    // Select language
    const languageSelect = page.locator('select[name="languages"]').first();
    if (await languageSelect.isVisible().catch(() => false)) {
      await languageSelect.selectOption('hindi');
    }
    
    // Step 7: Submit campaign
    const submitButton = page.locator('button[type="submit"], button:has-text("Generate"), button:has-text("Create")').first();
    await submitButton.click();
    
    // Step 8: Wait for generation (may take 5-30 seconds)
    await expect(page.locator('text=generating, text=campaign created, .campaign-result')).toBeVisible({ timeout: 30000 });
    
    // Step 9: Verify campaign appears in history
    await page.goto('/dashboard/history');
    await expect(page.locator('text=jaipur, text=jewelry, text=diwali')).toBeVisible();
    
    // Success - journey complete
    console.log('✅ Critical journey test passed: Signup to Campaign Created');
  });
});
