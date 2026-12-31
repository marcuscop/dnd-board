import { expect, test } from "@playwright/test";

test("a Monk chooses ability and damage independently on the sheet and through card targeting", async ({page, request}) => {
  const base = "/api/rooms/martial-rolls";
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=approval")).ok()).toBeTruthy();
  await page.goto("/martial-rolls/player=player-1/sheet");
  await page.getByRole("button", {name:"Open Scout"}).click();
  const row = page.locator(".attack-actions").filter({hasText:"Unarmed Strike"});
  const choice = row.getByLabel("Unarmed Strike attack option");
  await choice.selectOption("dexterity");
  await expect(row).toContainText("1 Bludgeoning");
  await choice.selectOption("martialStrength");
  await expect(row).toContainText("1d6 Bludgeoning");
  await page.getByRole("button", {name:"Back to sheets"}).click();
  await page.getByLabel("Search actions for Scout").fill("martial arts");
  const quick = page.getByRole("dialog", {name:"Quick action for Scout"});
  await quick.getByRole("option", {name:/Unarmed Strike/}).click();
  await quick.getByLabel("Attack option").selectOption("martialDexterity");
  await page.getByRole("button", {name:"Target Marina"}).click();
  const result = page.waitForResponse(r => r.url().includes("/rolls/attack?"));
  await quick.getByRole("button", {name:"Send to DM"}).click();
  expect((await (await result).json()).proposal.label).toContain("Dexterity · Martial Arts 1d6");
});
