import { test, expect } from "@playwright/test";
for (const locale of ["", "zh-CN/"]) {
  test("compare decision, market and capacity " + locale, async ({page}) => {
    await page.goto("lab/" + locale + "paths/");
    const lab = page.locator("#decision-lab");
    await expect(lab).toHaveAttribute("data-hydrated","true");
    const end = lab.locator("[data-end]");
    await expect(end).toHaveAttribute("data-end","1042992");
    await lab.locator("table").first().locator("button").nth(2).click();
    await expect(end).toHaveAttribute("data-end","955008");
    await lab.locator('[data-axis=weight]').selectOption("0");
    await expect(end).not.toHaveAttribute("data-end","955008");
    await lab.locator("table").last().locator("button").last().click();
    await expect(lab.locator('[data-axis=capital]')).toHaveValue("40000");
    await expect(lab.locator('[data-axis=participation]')).toHaveValue("50");
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy();
  });
}
