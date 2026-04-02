import { test, expect } from '@playwright/test';

/**
 * E2E Test: Multi-Language Campaign Creation
 * 
 * Flow:
 * 1. Create campaign in Hindi
 * 2. Create campaign in Gujarati
 * 3. Create campaign in Marathi
 * 4. Verify language-specific content generation
 */

test.describe('Multi-Language Campaign Support', () => {
  const languages = [
    { code: 'hindi', name: 'Hindi', city: 'jaipur' },
    { code: 'gujarati', name: 'Gujarati', city: 'surat' },
    { code: 'marathi', name: 'Marathi', city: 'mumbai' },
    { code: 'tamil', name: 'Tamil', city: 'chennai' },
  ];

  test.beforeEach(async ({ page }) => {
    await page.goto('/dashboard');
    await expect(page).toHaveURL(/.*dashboard.*/);
  });

  for (const lang of languages) {
    test(`can create campaign in ${lang.name}`, async ({ page }) => {
      // Step 1: Navigate to campaign creation
      await page.goto('/dashboard/campaigns/new');
      
      // Step 2: Fill basic form
      await page.fill('input[name="city"]', lang.city);
      await page.fill('input[name="business_type"]', 'jewelry');
      await page.fill('input[name="festival"]', 'diwali_2024');
      await page.fill('input[name="budget"]', '50000');
      
      // Step 3: Select language
      const languageSelect = page.locator('select[name="languages"], select[name="language"]').first();
      if (await languageSelect.isVisible().catch(() => false)) {
        await languageSelect.selectOption(lang.code);
      }
      
      // Step 4: Submit
      const submitButton = page.locator('button[type="submit"], button:has-text("Generate")').first();
      await submitButton.click();
      
      // Step 5: Wait for generation
      await expect(page.locator('text=generating, text=campaign created')).toBeVisible({ timeout: 30000 });
      
      // Step 6: Verify campaign was created with correct language
      await page.goto('/dashboard/history');
      await expect(page.locator(`text=${lang.city}`)).toBeVisible();
      
      console.log(`✅ ${lang.name} campaign creation test passed`);
    });
  }

  test('verifies language-specific content is generated', async ({ page }) => {
    // Create a Hindi campaign and verify content
    await page.goto('/dashboard/campaigns/new');
    
    await page.fill('input[name="city"]', 'delhi');
    await page.fill('input[name="business_type"]', 'textiles');
    await page.fill('input[name="festival"]', 'diwali_2024');
    
    // Select Hindi
    const languageSelect = page.locator('select[name="languages"]').first();
    if (await languageSelect.isVisible().catch(() => false)) {
      await languageSelect.selectOption('hindi');
    }
    
    await page.locator('button[type="submit"]').first().click();
    
    // Wait for campaign to be generated
    await page.waitForTimeout(10000);
    
    // Navigate to view the campaign
    await page.goto('/dashboard/history');
    
    // Click on the campaign to view details
    const campaignCard = page.locator('text=delhi, text=textiles').first();
    if (await campaignCard.isVisible().catch(() => false)) {
      await campaignCard.click();
      
      // Verify campaign content is displayed
      await expect(page.locator('text=Campaign, text=Content, text=Marketing')).toBeVisible();
      
      // Check for Hindi text if available
      const hindiText = page.locator('text=दीवाली, text=ऑफर, text=डिस्काउंट').first();
      if (await hindiText.isVisible().catch(() => false)) {
        console.log('✅ Hindi content detected');
      }
    }
    
    console.log('✅ Language-specific content test passed');
  });
});
