import { test, expect } from "@playwright/test";
import recorded from "../../src/data/exit-lab.json" with { type: "json" };

const paths = ["normal", "thin", "locked"];
const traces = paths.map(path => recorded.rows.find(row =>
  row.path === path && row.action === "sell")!);

for (const locale of ["en", "zh-CN"]) {
  test("exit comparison follows the recorded balances and quantities " + locale, async ({ page }) => {
    const money = new Intl.NumberFormat(locale, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const quantity = new Intl.NumberFormat(locale);
    await page.goto(locale === "en" ? "./" : "index.zh-CN/");
    const chart = page.locator(".exit-chart");
    const selected = chart.locator("table:visible");
    await expect(selected).toHaveAttribute("id", "balances-5");
    await expect(page.locator(".exit-timing time")).toHaveText(["09:30", "09:31", "09:36", "09:39"]);
    await expect(page.locator(".exit-takeaway")).toContainText("1.90");
    await expect(page.locator(".exit-takeaway")).toContainText("400");
    expect(traces.map(t => t.days[4].left)).toEqual([0, 0, 400]);
    expect(traces[2].days[4].nav - traces[0].days[4].nav).toBe(190);
    expect(traces[2].days[4].nav - traces[2].days[4].cash).toBe(380000);
    expect(traces[1].days[0].events.map(e => e.filled)).toEqual([0, 100, 100]);
    for (const [i, row] of traces.entries()) {
      const samples = await chart.locator("polyline").nth(i).evaluate(line =>
        Array.from((line as SVGPolylineElement).points, point => [point.x, point.y]));
      expect(samples).toEqual([[0, 0], ...row.days.map((d, k) => [20*(k+1), (1000-d.left)/10])]);
      expect(row.days.map(d => d.events.map(e => [e.ts, e.price]))).toEqual(
        traces[0].days.map(d => d.events.map(e => [e.ts, e.price])));
    }
    for (let i=0; i<5; i++) {
      await chart.locator(".exit-day").nth(i).click();
      await expect(selected).toHaveAttribute("id", "balances-" + (i+1));
      await expect(selected.locator("caption")).toContainText(money.format(traces[0].days[i].events[2].price/100));
      for (const row of traces) {
        const day = row.days[i];
        await expect(selected.locator('[data-path="' + row.path + '"] td')).toHaveText([
          quantity.format(day.left), money.format(day.cash/100), money.format(day.nav/100)
        ]);
      }
      expect(await selected.locator("tbody th").evaluateAll(cells => cells.every(cell =>
        cell.querySelector("span")!.getBoundingClientRect().right <=
        cell.getBoundingClientRect().left + parseFloat(getComputedStyle(cell).paddingLeft)))).toBe(true);
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    }
    await chart.locator("input").last().press("ArrowLeft");
    await expect(selected).toHaveAttribute("id", "balances-4");
    await chart.locator("summary").click();
    await expect(chart.locator("details")).toContainText("10%");
    await page.locator('[data-replay="events"]').click();
    await expect(page).toHaveURL(/paths\/#exit-lab$/);
    await expect(page.locator("#exit-lab [data-left]")).toHaveAttribute("data-left", "400");
  });

  test("day selection works without scripts " + locale, async ({browser, baseURL}) => {
    const page = await browser.newPage({baseURL, javaScriptEnabled: false, colorScheme: "dark",
      viewport:{width: 320, height:740}});
    await page.goto(locale === "en" ? "./" : "index.zh-CN/");
    await page.locator(".exit-day").first().click();
    const selected = page.locator(".exit-chart table:visible");
    await expect(selected).toHaveAttribute("id", "balances-1");
    await expect(selected.locator("tbody td:first-of-type")).toHaveText(["0","800","1,000"]);
    await page.close();
  });
}
