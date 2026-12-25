import { expect, test } from "@playwright/test";

test("a player chooses a legal feat and keeps its increase after reload", async ({ page }) => {
  await page.goto("/feat-training/player=player-1/sheet");
  const open = page.getByRole("button", {name: "Open Scout"});
  await open.click();
  const choices = page.locator(".progression-choice");
  const training = choices.filter({has: page.getByRole("button", {name: "Feat", exact: true})});
  await training.getByRole("button", {name: "Feat", exact: true}).click();
  await expect(training.locator('option[value="actor"]')).toHaveCount(0);
  await training.getByRole("combobox").selectOption("athlete");
  await training.getByRole("button", {name: "Apply"}).click();
  const ability = choices.filter({hasText:"Athlete Ability Score Increase"});
  await ability.getByRole("combobox").selectOption("dexterity");
  await ability.getByRole("button", {name: "Apply"}).click();
  await expect(ability).toHaveCount(0);
  await page.reload();
  await open.click();
  await expect(page.locator(".feature-list")).toContainText("Athlete");
  await expect(ability).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Campaign history" })).toHaveCount(0);
  await page.getByRole("button", { name: "Back to sheets" }).click();
  await page.getByRole("tab", { name: "History" }).click();
  await expect(page.getByRole("tabpanel")).toContainText("Athlete Ability Score Increase · Dexterity");
});
