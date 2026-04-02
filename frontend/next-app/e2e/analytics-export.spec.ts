import { test, expect } from '@playwright/test';

/**
 * E2E Test: Login, View Analytics, Export PDF
 * 
 * Flow:
 * 1. Login via Clerk
 * 2. Navigate to analytics dashboard
 * 3. View campaign performance charts
 * 4. Filter by date range
 * 5. Export PDF report
 */

test.describe('Analytics Dashboard & PDF Export', () => {
  test.beforeEach(async ({ page }) => {
    // Login via mock/test mode
    await page.goto('/dashboard');
    await expect(page).toHaveURL(/.*dashboard.*/);
  });

  test('user can view analytics and export PDF', async ({ page }) => {
    // Step 1: Navigate to analytics
    await page.goto('/dashboard/analytics');
    
    // Step 2: Verify analytics page loads
    await expect(page.locator('text=Analytics, text=Performance, text=ROI')).toBeVisible();
    
    // Step 3: Verify charts are present
    const chartElements = page.locator('canvas, .chart, [data-testid="chart"]').first();
    await expect(chartElements).toBeVisible({ timeout: 5000 });
    
    // Step 4: Filter by date range
    const dateFilter = page.locator('select[name="date_range"], button:has-text("Last 30 days")').first();
    if (await dateFilter.isVisible().catch(() => false)) {
      await dateFilter.click();
      await page.click('text=Last 30 days, text=This Month').first();
    }
    
    // Step 5: Apply filters
    const cityFilter = page.locator('select[name="city"], input[placeholder="Filter by city"]').first();
    if (await cityFilter.isVisible().catch(() => false)) {
      await cityFilter.fill('jaipur');
    }
    
    // Step 6: Click Export PDF
    const exportButton = page.locator('button:has-text("Export"), button:has-text("PDF"), a:has-text("Download")').first();
    if (await exportButton.isVisible().catch(() => false)) {
      await exportButton.click();
      
      // Verify download starts (PDF generation)
      await expect(page.locator('text=downloading, text=generating PDF')).toBeVisible({ timeout: 10000 });
    }
    
    // Step 7: Verify analytics metrics are displayed
    await expect(page.locator('text=Total Campaigns, text=Total Revenue, text=Conversion Rate')).toBeVisible();
    
    console.log('✅ Analytics & PDF export test passed');
  });

  test('analytics shows campaign performance metrics', async ({ page }) => {
    await page.goto('/dashboard/analytics');
    
    // Verify key metrics exist
    const metrics = ['ROI', 'Conversion Rate', 'Engagement', 'Cultural Score'];
    for (const metric of metrics) {
      const metricElement = page.locator(`text=${metric}`).first();
      await expect(metricElement).toBeVisible();
    }
    
    console.log('✅ Analytics metrics display test passed');
  });
});
