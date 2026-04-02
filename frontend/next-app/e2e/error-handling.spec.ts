import { test, expect } from '@playwright/test';

/**
 * E2E Test: Error Handling & Validation
 * 
 * Flow:
 * 1. Submit form with missing required fields
 * 2. Verify validation error messages
 * 3. Submit form with invalid data types
 * 4. Verify error handling
 * 5. Test 404 page
 */

test.describe('Error Handling & Form Validation', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/dashboard/campaigns/new');
  });

  test('shows validation errors for empty required fields', async ({ page }) => {
    // Step 1: Submit empty form
    const submitButton = page.locator('button[type="submit"]').first();
    await submitButton.click();
    
    // Step 2: Verify validation errors
    await expect(page.locator('text=required, text=Required')).toBeVisible();
    await expect(page.locator('text=city is required, text=Please enter a city')).toBeVisible({ timeout: 3000 });
    
    console.log('✅ Validation error test passed');
  });

  test('shows error for invalid budget value', async ({ page }) => {
    // Step 1: Fill form with invalid budget
    await page.fill('input[name="city"]', 'jaipur');
    await page.fill('input[name="business_type"]', 'jewelry');
    await page.fill('input[name="budget"]', '-100'); // Invalid negative budget
    
    // Step 2: Submit
    const submitButton = page.locator('button[type="submit"]').first();
    await submitButton.click();
    
    // Step 3: Verify error message
    await expect(page.locator('text=invalid, text=must be positive, text=greater than 0')).toBeVisible({ timeout: 3000 });
    
    console.log('✅ Invalid budget validation test passed');
  });

  test('handles API errors gracefully', async ({ page }) => {
    // Step 1: Fill form with data that might trigger API error
    await page.fill('input[name="city"]', 'invalid_city_that_does_not_exist');
    await page.fill('input[name="business_type"]', 'test');
    await page.fill('input[name="budget"]', '1000');
    
    // Step 2: Submit
    const submitButton = page.locator('button[type="submit"]').first();
    await submitButton.click();
    
    // Step 3: Verify error toast or message appears
    const errorToast = page.locator('[role="alert"], .toast, .error-message, text=error, text=something went wrong').first();
    await expect(errorToast).toBeVisible({ timeout: 10000 });
    
    // Step 4: Verify app doesn't crash (form still visible)
    await expect(page.locator('form, input[name="city"]')).toBeVisible();
    
    console.log('✅ API error handling test passed');
  });

  test('shows 404 page for non-existent routes', async ({ page }) => {
    // Step 1: Navigate to non-existent route
    await page.goto('/this-page-does-not-exist');
    
    // Step 2: Verify 404 content
    await expect(page.locator('text=404, text=Not Found, text=Page not found')).toBeVisible();
    
    // Step 3: Verify home link
    const homeLink = page.locator('a:has-text("Home"), a:has-text("Go Home"), button:has-text("Home")').first();
    await expect(homeLink).toBeVisible();
    
    console.log('✅ 404 page test passed');
  });
});
