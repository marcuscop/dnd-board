import { expect, test } from "@playwright/test";

test("the owner can choose a lower AC and the DM sees the saved choice", async ({ page }) => {
  await page.goto("/armor-choice/player=player-1/sheet");
  const open = page.getByRole("button", { name: "Open Scout" });
  await open.click();
  const calculation = page.getByLabel("Armor Class calculation");
  await expect(calculation).toHaveValue("auto");
  await calculation.selectOption("standard");
  await expect(calculation).toHaveValue("standard");
  await page.goto("/armor-choice/player=dm/sheet");
  await open.click();
  await expect(calculation).toHaveValue("standard");
  await calculation.selectOption("mageArmor");
  await expect(calculation).toHaveValue("mageArmor");
});
