import { test, expect } from "@playwright/test";

for (const locale of ["en", "zh-CN"]) {
  const replay = locale === "en" ? "lab/fills/" : "lab/zh-CN/fills/";
  const other = locale === "en" ? "lab/zh-CN/fills/" : "lab/fills/";
  test("tickets reconcile with balances, restrictions and timing " + locale, async ({ page }) => {
    const errors: string[] = [];
    const scripts: string[] = [];
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("request", (request) => {
      if (request.resourceType() === "script") scripts.push(request.url());
    });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto(locale === "en" ? "./" : "index.zh-CN/");
    await expect(page.locator(".lot-lab")).toHaveCount(0);
    expect(scripts.some((url) => url.includes("/LotReplay."))).toBe(false);
    await page.locator('[data-replay="lots"]').click();
    await expect(page).toHaveURL(new RegExp(replay + "$"));
    const lab = page.locator(".lot-lab");
    await expect(lab).toHaveAttribute("data-ready", "true");
    expect(scripts.some((url) => url.includes("/LotReplay."))).toBe(true);
    await expect(lab).toHaveAttribute("data-tick", "14");
    const plate = lab.locator(".lot-plate");
    await expect(plate.locator("[data-ticket]")).toHaveCount(30);
    for (const [i, expected] of [
      [0, 10, 0, 0, 0, 0],
      [0, 2, 2, 2, 2, 2],
      [4, 0, 0, 2, 2, 2],
    ].entries()) {
      expect(
        await plate
          .locator('[data-lane="' + i + '"] [data-lots]')
          .evaluateAll((nodes) => nodes.map((n) => Number(n.getAttribute("data-lots")))),
      ).toEqual(expected);
    }
    await expect(lab.locator(".lot-totals tbody tr").last().locator("td")).toHaveText([
      "400",
      "5,242.40",
      "9,042.40",
    ]);
    await expect(lab.locator(".lot-finding")).toContainText("1.90");
    await expect(lab.locator(".lot-finding")).toContainText("3,798.10");
    await expect(lab.locator(".lot-finding")).toContainText("3,800.00");
    await expect(lab.locator(".lot-finding")).toContainText("9.50");
    await expect(lab.locator("[data-held]")).toHaveText("400");
    const tools = lab.locator(".board-tools button");
    await tools.nth(2).click();
    await expect(plate).toHaveAttribute("data-elevation", "90.0");
    await plate.locator('[data-cell="2:1"][data-lots]').click();
    await expect(lab).toHaveAttribute("data-tick", "2");
    await expect(lab.locator("[data-fill]")).toHaveText("0");
    await expect(lab.locator(".lot-explanation")).toContainText(/lower limit|跌停/);
    await expect(lab.locator(".lot-finding")).toHaveCount(0);
    await plate.locator('[data-cell="1:1"]').last().click();
    await expect(lab.locator(".lot-receipt")).toHaveAttribute("data-account", "thin");
    await expect(lab.locator("[data-held]")).toHaveText("800");
    const scrub = lab.locator("input");
    await scrub.press("Home");
    await expect(lab).toHaveAttribute("data-tick", "0");
    await expect(lab.locator(".lot-totals table")).toHaveCount(0);
    await expect(lab.locator(".lot-times button")).toHaveText(["09:30", "09:36", "09:39"]);
    await scrub.press("ArrowRight");
    await expect(lab).toHaveAttribute("data-tick", "1");
    await expect(lab.locator(".lane-choices strong")).toHaveText(["500", "900", "1,000"]);
    await expect(lab.locator(".lot-explanation")).toContainText("100");
    const choices = lab.locator("select");
    await choices.last().selectOption("half");
    await expect(lab.locator("[data-fill]")).toHaveText("200");
    await expect(lab.locator(".lot-explanation")).toContainText("250");
    await choices.last().selectOption("halt");
    await expect(lab.locator(".lot-explanation")).toContainText(/suspended|停牌/);
    await choices.first().selectOption("wait");
    await expect(lab.locator(".lane-choices strong")).toHaveText(["1,000", "1,000", "1,000"]);
    await choices.first().selectOption("reduce");
    await lab.locator('[data-market="normal"]').click();
    await lab.locator(".lot-times button").last().click();
    await expect(lab.locator("[data-held]")).toHaveText("500");
    await expect(lab.locator("[data-fill]")).toHaveText("0");
    await choices.first().selectOption("hold");
    await lab.locator(".lot-days button").last().click();
    await expect(lab.locator(".lane-choices strong")).toHaveText(["1,000", "1,000", "1,000"]);
    await expect(lab.locator(".lot-totals tr").last().locator("td")).toHaveText([
      "1,000",
      "45.00",
      "9,545.00",
    ]);
    await page.locator("#product-theme").click();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await page.locator("[data-site-locale]").click();
    await expect(page).toHaveURL(new RegExp(other + "$"));
    await expect(lab).toHaveAttribute("data-ready", "true");
    expect(errors).toEqual([]);
  });

  test("closing summary is readable without JavaScript " + locale, async ({ browser, baseURL }) => {
    const page = await browser.newPage({
      baseURL,
      javaScriptEnabled: false,
      colorScheme: "dark",
      viewport: { width: 320, height: 740 },
    });
    try {
      await page.goto(replay);
      await expect(page.locator(".lot-story noscript")).toBeVisible();
      await expect(page.locator(".lot-plate")).toBeVisible();
      await expect(page.locator(".lot-plate [data-ticket]")).toHaveCount(30);
      await expect(page.locator(".lot-transport")).toBeHidden();
      await expect(page.locator(".lot-choices")).toBeHidden();
      await expect(page.locator(".lot-totals tr").last().locator("td")).toHaveText([
        "400",
        "5,242.40",
        "9,042.40",
      ]);
      await page.locator(".lot-kicker a").click();
      await expect(page.locator(".exit-chart")).toBeVisible();
    } finally {
      await page.close();
    }
  });
}

test("rotate, replay and interrupt an animated transfer", async ({ page }) => {
  await page.goto("lab/fills/");
  const lab = page.locator(".lot-lab");
  await expect(lab).toHaveAttribute("data-ready", "true");
  const plate = lab.locator("svg.lot-plate");
  await plate.scrollIntoViewIfNeeded();
  const box = (await plate.boundingBox())!;
  const x = box.x + box.width * 0.5,
    y = box.y + box.height * 0.5;
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x - box.width * 0.23, y + box.height * 0.15, { steps: 6 });
  await page.mouse.up();
  await expect(plate).not.toHaveAttribute("data-yaw", "-17.0");
  await expect(lab).toHaveAttribute("data-tick", "14");
  await lab.locator(".board-tools button").last().click();
  await expect(plate).toHaveAttribute("data-yaw", "-17.0");
  const first = plate.locator('[data-lane="0"] [data-ticket="9"] use');
  const closed = await first.getAttribute("transform");
  await lab.locator("[data-play]").click();
  await expect(first).not.toHaveAttribute("transform", closed!);
  await expect(lab).toHaveAttribute("data-tick", "1");
  await lab.locator("[data-play]").click();
  await expect(lab.locator("[data-play]")).toContainText("Play");
  await lab.locator(".lot-days button").first().click();
  await lab.locator(".lot-transport button").nth(1).click();
  await expect(lab).toHaveAttribute("data-tick", "1");
  await lab.locator(".lot-transport button").last().click();
  await expect(lab).toHaveAttribute("data-tick", "2");
  await expect(first).toHaveAttribute("transform", closed!);
  await expect(plate.locator("[data-ticket]")).toHaveCount(30);
});
