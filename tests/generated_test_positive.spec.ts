import { test, expect } from '@playwright/test';

test('login should be successful', async ({ page }) => {
    // Step 1: Navigate to the login page
    await page.goto('https://practicetestautomation.com/practice-test-login/');

    // Step 2: Wait for the page to load
    await page.waitForTimeout(5000);

    // Step 3: Fill in login credentials
    await page.getByRole('textbox', { name: 'Username' }).fill(process.env.TEST_USERNAME || '');
    await page.getByRole('textbox', { name: 'Password' }).fill(process.env.TEST_PASSWORD || '');

    // Step 4: Click the login button
    await page.getByRole('button', { name: 'Submit' }).click();

    // Step 5: Wait after login
    await page.waitForTimeout(5000);

    // Step 6: Take a snapshot after login
    // (This step is not directly translatable to code, but you can use page.screenshot() if needed)

    // Step 7: Verify successful login by checking for the presence of the logout link
    const logoutLink = await page.getByRole('link', { name: 'Log out' });
    await expect(logoutLink).toBeVisible();

    // Step 8: Close the browser
    await page.close();
});