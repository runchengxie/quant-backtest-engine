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

for (const locale of ["", "zh-CN/"]) {
  test("follow an exit across blocked days " + locale, async ({page}) => {
    await page.goto("lab/" + locale + "paths/#exit-lab");
    const lab = page.locator("#exit-lab");
    await expect(lab).toHaveAttribute("data-hydrated","true");
    const left = lab.locator("[data-left]");
    await expect(left).toHaveAttribute("data-left","400");
    await expect(lab.locator(".exit-tape strong")).toContainText("09:30");
    const controls = lab.locator(".exit-tape button");
    await controls.last().click();
    await expect(lab.locator("input")).toHaveValue("3");
    await controls.nth(2).click();
    await expect(lab.locator("[data-fill]")).toHaveAttribute("data-fill","100");
    await lab.locator("select").first().selectOption("thin");
    await expect(left).toHaveAttribute("data-left","0");
    await lab.locator("select").last().selectOption("wait");
    await expect(left).toHaveAttribute("data-left","200");
    await controls.nth(1).click();
    await controls.first().click();
    await expect(lab.locator("input")).not.toHaveValue("0");
    await controls.first().click();
    await lab.locator("summary").last().click();
    await expect(lab.locator("table").last().locator("tbody tr").first().locator("td")).toHaveText(["-700","-100","-200","-100"]);
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBeTruthy();
  });
}
