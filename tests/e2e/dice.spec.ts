import { expect, test } from "@playwright/test";

test("the dice tray previews each die and displays its live total", async ({ page }) => {
  await page.setViewportSize({ width: 1000, height: 600 });
  await page.goto("/dice-tray/player=dm/sheet");
  await page.getByRole("button", { name: "Open dice roller" }).focus();
  await expect(page.locator(".die-preview svg")).toHaveCount(6);
  for (const sides of [4, 6, 8, 10, 12, 20]) {
    const button = page.getByRole("button", { name: "Roll D" + sides, exact: true });
    await button.click();
    const badge = page.locator(`.ad-hoc-result-slot [data-die="d${sides}"]`);
    await expect(badge.locator("svg")).toBeVisible();
    const total = Number(await badge.locator("strong").innerText());
    expect(total).toBeGreaterThan(0);
    expect(total).toBeLessThanOrEqual(sides);
  }
});
