import { expect, test } from "@playwright/test";

test("DM confirms submersion separately from a character's own defenses", async ({ page, context }) => {
  const dm = await context.newPage();
  await dm.goto("/underwater/player=dm/sheet");
  await page.goto("/underwater/player=player-1/sheet");
  await dm.getByRole("button", { name: "Open Rose" }).click();
  const setting = dm.getByRole("checkbox", { name: "Underwater" });
  const badge = page.locator(".condition-pill").filter({ hasText: "Underwater · Fire resistance" });
  await setting.click();
  await expect(setting).toBeChecked();
  await expect(badge).toBeVisible();
  await page.reload();
  await expect(badge).toBeVisible();
  await page.getByRole("button", { name: "Open Rose" }).click();
  await expect(page.getByRole("checkbox", { name: "Underwater" })).toHaveCount(0);
  await expect(page.getByLabel("Rose character sheet").getByText("Underwater · Fire resistance", { exact: true })).toBeVisible();
  await setting.click();
  await expect(setting).not.toBeChecked();
  await expect(page.getByText("Underwater · Fire resistance", { exact: true })).toHaveCount(0);
});
