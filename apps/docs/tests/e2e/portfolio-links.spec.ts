import { expect, test } from "@playwright/test";

const base = "https://runchengxie.com/quant-backtest-engine/";
const entries = ["", "index.zh-CN/", "lab/fills/", "lab/zh-CN/fills/"];

test("shared backtest links identify the exercise and use the published domain", async ({ page }) => {
  const map = await page.request.get("sitemap.xml");
  expect(map.ok()).toBe(true);
  const urls = Array.from((await map.text()).matchAll(/<loc>([^<]+)<\/loc>/g), match => match[1]);
  expect(urls.every(url => url.startsWith(base))).toBe(true);
  const titles = new Set<string>();
  for (const entry of entries) {
    const url = base + entry;
    expect(urls).toContain(url);
    await page.goto(entry || "./");
    const question = (await page.locator(".exit-copy h1, #lot-title").innerText()).replace(/\s/g, "");
    const title = await page.title();
    titles.add(title);
    expect(title.replace(/\s/g, "")).toBe(question + "·quant-backtest-engine");
    await expect(page.locator('link[rel="canonical"]')).toHaveAttribute("href", url);
    await expect(page.locator('meta[property="og:url"]')).toHaveAttribute("content", url);
    await expect(page.locator('meta[property="og:title"]')).toHaveAttribute("content", title);
    const description = await page.locator('meta[name="description"]').getAttribute("content");
    expect(description).toMatch(entry.includes("zh-CN") ? /模拟/ : /simulated/);
    await expect(page.locator('meta[property="og:description"]')).toHaveAttribute("content", description!);
  }
  expect(titles.size).toBe(entries.length);
});
