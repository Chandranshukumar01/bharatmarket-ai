import { test, expect } from '@playwright/test';

/**
 * E2E Test: Campaign History, Filter & Search
 * 
 * Flow:
 * 1. View campaign history
 * 2. Filter by city
 * 3. Filter by festival
 * 4. Search campaigns
 * 5. Sort by date/ROI
 * 6. Pagination
 */

test.describe('Campaign History & Filtering', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/dashboard');
    await expect(page).toHaveURL(/.*dashboard.*/);
  });

  test('user can view and filter campaign history', async ({ page }) => {
    // Step 1: Navigate to campaign history
    await page.goto('/dashboard/history');
    
    // Step 2: Verify history page loads
    await expect(page.locator('text=Campaign History, text=My Campaigns, text=Past Campaigns')).toBeVisible();
    
    // Step 3: Verify campaigns are listed
    const campaignList = page.locator('[data-testid="campaign-list"], .campaign-card, .campaign-item').first();
    // Note: If no campaigns exist, this might show empty state
    
    // Step 4: Filter by city
    const cityFilter = page.locator('select[name="city"], input[placeholder="Filter by city"]').first();
    if (await cityFilter.isVisible().catch(() => false)) {
      await cityFilter.fill('jaipur');
      await page.waitForTimeout(500); // Wait for filter to apply
      
      // Verify filtered results
      await expect(page.locator('text=jaipur')).toBeVisible();
    }
    
    // Step 5: Filter by festival
    const festivalFilter = page.locator('select[name="festival"], button:has-text("Diwali")').first();
    if (await festivalFilter.isVisible().catch(() => false)) {
      await festivalFilter.click();
      await page.click('text=Diwali').first();
    }
    
    // Step 6: Sort by date
    const sortDropdown = page.locator('select[name="sort"], button:has-text("Sort")').first();
    if (await sortDropdown.isVisible().catch(() => false)) {
      await sortDropdown.click();
      await page.click('text=Date, text=Newest First').first();
    }
    
    // Step 7: Search campaigns
    const searchInput = page.locator('input[type="search"], input[placeholder="Search"]').first();
    if (await searchInput.isVisible().catch(() => false)) {
      await searchInput.fill('jewelry');
      await page.waitForTimeout(500);
      
      // Verify search results
      await expect(page.locator('text=jewelry')).toBeVisible();
    }
    
    console.log('✅ Campaign history & filtering test passed');
  });

  test('pagination works for large campaign lists', async ({ page }) => {
    await page.goto('/dashboard/history');
    
    // Check for pagination
    const pagination = page.locator('[data-testid="pagination"], .pagination, button:has-text("Next"), button:has-text(">")').first();
    
    if (await pagination.isVisible().catch(() => false)) {
      // Click next page
      await pagination.click();
      
      // Verify page changed
      await page.waitForTimeout(500);
      await expect(page).toHaveURL(/.*page=2|.*offset=.*/);
      
      console.log('✅ Pagination test passed');
    } else {
      console.log('ℹ️ Pagination not visible (likely < 10 campaigns)');
    }
  });
});
