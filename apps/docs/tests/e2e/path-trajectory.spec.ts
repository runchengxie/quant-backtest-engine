import { test, expect } from "@playwright/test";
for (const locale of ["", "zh-CN/"]) {
  test(`recorded trajectories preserve the shared scale and selected account ${locale}`, async ({ page }) => {
    await page.goto(`learn/${locale}paths/`);
    const deep=page.locator('.path-lane[data-preset="deep"]');
    const plot=deep.locator('.path-plot[data-trajectory="true"]');
    await expect(plot).toBeVisible();
    await expect(page.locator(".path-lane:visible")).toHaveCount(2);
    await expect(plot.locator("polyline")).toHaveCount(0);
    await page.locator(".pair-actions button").first().click();
    await expect(page.locator(".pair-values b")).toHaveText(["+400", "-4000"]);
    await expect(page.locator(".path-lane:visible .path-cursor")).toHaveCount(2);
    await expect(plot.locator('.path-record-quantity strong')).toHaveText(['0','500','1,000']);
    await plot.locator('button').nth(1).click();
    await expect(deep).toHaveAttribute('data-active','true');
    await expect(deep.locator('.path-summary [data-field="quantity"] strong')).toHaveAttribute('data-value','500');
    await expect(deep.locator('.path-summary [data-field="cash"] strong')).toHaveAttribute('data-value','5000');
    await plot.locator("button").last().click();
    await expect(page.locator(".pair-values b")).toHaveText(["+800", "-8000"]);
    await page.locator(".branch-start").click();
    await expect(page.locator(".learning-workbench")).toHaveAttribute("data-current-event","paths.thin.1");
    await page.locator('[data-branch="feedback"]').click();
    await expect(page.locator(".pair-values b")).toHaveText(["-100", "+1000"]);
    await page.locator('[data-branch="market-up"]').click();
    await expect(page.locator(".pair-values b")).toHaveText(["0", "-50"]);
    const width=await page.evaluate(()=>({scroll:document.documentElement.scrollWidth,viewport:innerWidth}));
    expect(width.scroll).toBeLessThanOrEqual(width.viewport+1);
  });
}
