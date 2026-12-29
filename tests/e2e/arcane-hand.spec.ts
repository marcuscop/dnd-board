import { expect, test } from "@playwright/test";

test("the hand holds one creature and the DM tracks the object separately", async ({ page }) => {
  await page.goto("/arcane-hand/player=dm/sheet");
  const dialog = page.getByRole("dialog", { name: "Quick action for Rose" });
  async function pick(repeating = false) {
    await page.getByLabel("Search actions for Rose").fill(repeating ? "Repeat Arcane Hand" : "Arcane Hand");
    await dialog.getByRole("option", { name: repeating ? /Repeat Bigby/ : /Bigby/ }).click();
  }
  await pick();
  await expect(dialog).toContainText("120 feet");
  await dialog.getByLabel("Hand effect").selectOption("grasp");
  await page.getByRole("button", { name: "Target Guard" }).click();
  await dialog.getByLabel(/confirm the components/).check();
  await dialog.getByRole("button", { name: /Confirm action/ }).click();
  await page.getByRole("button", { name: "Fail without rolling" }).click();
  await expect(page.getByText(/Grappled by .*Arcane Hand/)).toBeVisible();
  await page.reload();
  await page.getByLabel("Search actions for Guard").fill("Escape Arcane Hand");
  await expect(page.getByRole("option", { name: /Escape Arcane Hand/ })).toHaveCount(2);
  await page.keyboard.press("Escape");
  await pick(true);
  await expect(dialog).toContainText("Holding Guard");
  await dialog.getByLabel("Hand effect").selectOption("crush");
  await dialog.getByLabel("Crush the held creature.").check();
  await dialog.getByRole("button", { name: "Use Bonus Action" }).click();
  await expect(dialog).toHaveCount(0);
  await pick(true);
  await dialog.getByRole("button", { name: "Release hold" }).click();
  await expect(page.getByText(/Grappled by .*Arcane Hand/)).toHaveCount(0);
  await pick(true);
  await dialog.getByLabel("Hand effect").selectOption("interpose");
  await dialog.getByLabel(/confirm movement/).check();
  await dialog.getByRole("button", { name: "Use Bonus Action" }).click();
  await expect(dialog).toHaveCount(0);
  await pick(true);
  await dialog.getByLabel(/Apply Half Cover/).click();
  await expect(dialog).toHaveCount(0);
  await pick(true);
  await expect(dialog).toContainText("Half Cover applied");
  await dialog.getByLabel("Hand HP after damage").fill("0");
  await dialog.getByRole("button", { name: "Destroy hand" }).click();
  await expect(page.locator(".concentration-pill")).toHaveCount(0);
});
