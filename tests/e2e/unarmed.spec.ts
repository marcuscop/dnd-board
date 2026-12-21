import { expect, test } from "@playwright/test";

test("a basic unarmed strike shows fixed damage and rolls only the attack die", async ({ page }) => {
  await page.goto("/unarmed/player=player-1/sheet");
  await page.getByRole("button", { name: "Open Scout" }).click();
  const row = page.locator(".attack-actions").filter({ hasText: "Unarmed Strike" });
  await expect(row).toContainText("Strength · 1 Bludgeoning");
  const result = page.waitForResponse(r => r.url().includes("/rolls/attack") && r.request().method() === "POST");
  await row.getByRole("button", { name: "Attack", exact: true }).click();
  const { roll } = await (await result).json();
  expect(roll.modifier).toBe(4);
  expect(roll.damageComponents[0]).toMatchObject({ total: 3, dice: [] });
  await expect(row).not.toContainText("0d4");
});
