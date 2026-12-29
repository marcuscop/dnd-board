import { expect, test } from "@playwright/test";

test("the dice tray previews each die and displays its live total", async ({ page }) => {
  await page.setViewportSize({ width: 1000, height: 600 });
  await page.goto("/dice-tray/player=dm/sheet");
  await page.getByRole("button", { name: "Open dice roller" }).click();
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

test("the main dice button stays beside settings and keeps results across sheet visits", async ({ page }) => {
  await page.setViewportSize({width:390, height:740});
  await page.goto("/dice-button/player=dm/sheet");
  const button = page.getByRole("button", {name:"Open dice roller"});
  const settings = page.getByRole("button", {name:"Settings", exact:true});
  const dialog = page.getByRole("dialog", {name:"Dice roller"});
  await expect(button).toBeVisible();
  const box = (await button.boundingBox())!;
  const cog = (await settings.boundingBox())!;
  expect(box.y).toBeCloseTo(cog.y);
  expect(box.x + box.width).toBeLessThan(cog.x);
  await page.mouse.move(388, 370);
  await expect(dialog).toBeHidden();
  await button.click();
  await expect(dialog).toBeInViewport({ratio:0.98});
  await dialog.getByRole("button", {name:"Roll D6", exact:true}).click();
  const total = dialog.locator('.ad-hoc-result-slot [data-die="d6"] strong');
  const result = await total.innerText();
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await page.getByRole("button", {name:"Open Marina"}).click();
  const sheet = page.getByRole("dialog", {name:"Marina character sheet"});
  await expect(sheet).toBeVisible();
  await expect(sheet.locator(".dice-launch")).toHaveCount(0);
  await expect(page.locator(".sheet-header .dice-launch")).toHaveCount(1);
  await sheet.getByRole("button", {name:"Back to sheets"}).click();
  await button.click();
  await expect(total).toHaveText(result);
  await dialog.getByRole("button", {name:"Close dice roller"}).click();
  await expect(dialog).toBeHidden();
});
