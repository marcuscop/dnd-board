import { expect, test } from "@playwright/test";

test("a player tracks a heavy push in Quick Search, then releases it from the sheet", async ({page, context, request}) => {
  await request.post("/api/rooms/loads/encounter?playerKey=dm", {
    data: [1,2].map(i => ({participantId: "player-" + i, initiative:20-i}))
  });
  const dm = await context.newPage();
  await dm.goto("/loads/player=dm/sheet");
  await page.goto("/loads/player=player-1/sheet");
  await dm.getByRole("button", {name:"Open Rose"}).click();
  const summary = dm.locator("summary").filter({hasText:"Carrying capacity"});
  await expect(summary).toBeVisible();
  await page.getByLabel("Search actions for Rose").fill("push");
  const quick = page.getByRole("dialog", {name:"Quick action for Rose"});
  await quick.getByRole("option", {name:/Carrying capacity/}).click();
  await quick.getByLabel("Creature size").selectOption("medium");
  await expect(quick).toContainText("Carry 210 lb");
  await quick.getByLabel("Load (lb)").fill("300");
  await expect(quick.getByRole("button", {name:"Record load"})).toBeDisabled();
  await quick.getByLabel("Load type").selectOption("push");
  await quick.getByRole("button", {name:"Record load"}).click();
  await expect(summary).toContainText("Speed capped at 5 ft");
  await page.reload();
  await page.getByRole("button", {name:"Open Rose"}).click();
  await page.locator("summary").filter({hasText:"Carrying capacity"}).click();
  await page.getByRole("button", {name:"Release load"}).click();
  await expect(summary).toHaveText("Carrying capacity");
});
