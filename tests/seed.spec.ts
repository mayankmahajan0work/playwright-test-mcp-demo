import { test, expect } from '@playwright/test';

//test.use({ storageState: 'auth_state.json' });

test.describe('Start  Application', () => {
  test('Navigate to Homes Page', async ({ page }) => {
    // 1. Open application (starting from Home page)
    const baseUrl = process.env.BASE_URL;
    if (!baseUrl) {
      throw new Error('BASE_URL environment variable is required');
    }
    await page.goto(baseUrl);
    console.log('✅ Home page loaded successfully');
  });
});