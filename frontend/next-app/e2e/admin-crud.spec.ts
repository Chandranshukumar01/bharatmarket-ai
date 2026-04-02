import { test, expect } from '@playwright/test';

/**
 * E2E Test: Admin CRUD Operations
 * 
 * Flow:
 * 1. Login as admin
 * 2. Create new campaign
 * 3. Edit campaign
 * 4. Delete campaign
 * 5. Verify deletion
 */

test.describe('Admin Campaign Management', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/dashboard');
    await expect(page).toHaveURL(/.*dashboard.*/);
  });

  test('admin can create, edit, and delete campaign', async ({ page }) => {
    // Step 1: Navigate to campaign creation
    await page.goto('/dashboard/campaigns/new');
    
    // Step 2: Fill campaign form
    await page.fill('input[name="city"]', 'mumbai');
    await page.fill('input[name="business_type"]', 'fashion');
    await page.fill('input[name="festival"]', 'diwali_2024');
    await page.fill('input[name="budget"]', '50000');
    
    // Select language
    const languageSelect = page.locator('select[name="languages"]').first();
    if (await languageSelect.isVisible().catch(() => false)) {
      await languageSelect.selectOption('hindi');
    }
    
    // Step 3: Create campaign
    const createButton = page.locator('button:has-text("Create"), button[type="submit"]').first();
    await createButton.click();
    
    // Step 4: Wait for creation and get campaign ID from URL or page
    await page.waitForURL(/.*campaign.*|.*dashboard.*/, { timeout: 15000 });
    
    // Step 5: Navigate to campaign list
    await page.goto('/dashboard/campaigns');
    
    // Step 6: Find the created campaign
    const campaignCard = page.locator('text=mumbai, text=fashion').first();
    await expect(campaignCard).toBeVisible({ timeout: 5000 });
    
    // Step 7: Click edit
    const editButton = page.locator('button:has-text("Edit"), a:has-text("Edit"]').first();
    await editButton.click();
    
    // Step 8: Modify campaign
    await page.fill('input[name="budget"]', '75000');
    
    // Step 9: Save changes
    const saveButton = page.locator('button:has-text("Save"), button:has-text("Update")').first();
    await saveButton.click();
    
    // Step 10: Verify update
    await page.goto('/dashboard/campaigns');
    await expect(page.locator('text=75000')).toBeVisible();
    
    // Step 11: Delete campaign
    const deleteButton = page.locator('button:has-text("Delete"), button[aria-label="Delete"]').first();
    await deleteButton.click();
    
    // Step 12: Confirm deletion
    const confirmButton = page.locator('button:has-text("Confirm"), button:has-text("Yes")').first();
    if (await confirmButton.isVisible().catch(() => false)) {
      await confirmButton.click();
    }
    
    // Step 13: Verify deletion
    await page.reload();
    await expect(page.locator('text=mumbai fashion campaign')).not.toBeVisible();
    
    console.log('✅ Admin CRUD test passed');
  });
});
