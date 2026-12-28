import { expect, test } from "@playwright/test";

test("approve Holy Water against an Undead target and resolve separate cards", async ({page, context, request}) => {
  const base = "/api/rooms/holy-water";
  expect((await request.post(base + "/sheet/player-1/inventory?playerKey=dm", {
    data: {action: "grant", item: "holyWater"}
  })).ok()).toBeTruthy();
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=adjudication")).ok()).toBeTruthy();
  const dm = await context.newPage();
  const defender = await context.newPage();
  await dm.goto("/holy-water/player=dm/sheet");
  await defender.goto("/holy-water/player=player-2/sheet");
  await page.goto("/holy-water/player=player-1/sheet");
  await page.getByLabel("Search actions for Rose").fill("holy");
  const quick = page.getByRole("dialog", {name: "Quick action for Rose"});
  await quick.getByRole("option", {name: /^Throw Holy Water/}).click();
  await expect(quick).toContainText("2d8 Radiant only to Fiends and Undead");
  const card = page.getByRole("button", {name: "Target Guard"});
  await card.click();
  await expect(card).toHaveAttribute("aria-pressed", "true");
  await quick.getByLabel("Distance in feet").fill("20");
  await quick.getByLabel(/flask ready/).check();
  await quick.getByRole("button", {name: "Send to DM"}).click();
  const review = dm.getByRole("article", {name: "Pending action"});
  await expect(review).toContainText("Holy Water → Guard · 20 ft · DC 11 Dexterity");
  await dm.getByRole("button", {name: "Open Guard"}).click();
  await expect(dm.getByLabel("Guard character sheet")).toContainText("Creature type · Undead");
  await dm.getByRole("button", {name: "Back to sheets"}).click();
  await review.getByRole("button", {name: "Approve"}).click();
  const save = defender.getByRole("region", {name: "Saving throw for Guard"});
  await save.getByRole("button", {name: "Fail without rolling"}).click();
  const guard = page.locator('[data-roll-drop-sheet-id="player-2"]');
  await expect(guard).toContainText("Voluntary failure");
  await expect(guard).toContainText(/HP (8[4-9]|9[0-8])\/100/);
  await expect(page.locator('[data-roll-drop-sheet-id="player-1"]')).toContainText("2d8 Radiant");
});

test("a Humanoid still saves and sees why the throw dealt no damage", async ({page, request}) => {
  const base = "/api/rooms/holy-water-sheet/sheet/";
  expect((await request.post(base + "player-1/inventory?playerKey=dm", {
    data: {action: "grant", item: "holyWater"}
  })).ok()).toBeTruthy();
  expect((await request.post(base + "player-2/conditions/stunned?playerKey=dm&active=true")).ok()).toBeTruthy();
  await page.goto("/holy-water-sheet/player=player-1/sheet");
  await page.getByRole("button", {name: "Open Rose"}).click();
  const sheet = page.getByLabel("Rose character sheet");
  await expect(sheet).not.toContainText("Creature type ·");
  await sheet.locator("summary").filter({hasText: "Throw Holy Water"}).click();
  const action = sheet.getByRole("group", {name: "Throw Holy Water"});
  await action.getByLabel("Holy Water target").selectOption({label: "Guard"});
  await action.getByLabel("Distance in feet").fill("15");
  await action.getByLabel(/flask ready/).check();
  await action.getByRole("button", {name: "Confirm throw"}).click();
  await expect(action).toHaveCount(0);
  await page.getByRole("button", {name: "Back to sheets"}).click();
  const guard = page.locator('[data-roll-drop-sheet-id="player-2"]');
  await expect(guard).toContainText("Automatic failure · No damage");
  await expect(guard).toContainText("HP 100/100");
  await expect(page.locator('[data-roll-drop-sheet-id="player-1"]')).not.toContainText("2d8 Radiant");
});
