import { expect, test } from "@playwright/test";

test("wind clears fog and players resolve flight before ending the turn", async ({page, context, request}) => {
  expect((await request.post("/api/rooms/wind/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({participantId:"player-" + i, initiative:20 - i}))
  })).ok()).toBeTruthy();
  const owner = await context.newPage();
  await owner.goto("/wind/player=player-1/sheet");
  await page.goto("/wind/player=dm/sheet");
  await page.getByRole("button", {name:"Open Rose"}).click();
  const summary = page.locator("summary").filter({hasText:"Precipitation and wind"});
  await summary.click();
  await page.getByLabel("Unseen in ordinary dense fog").click();
  await expect(summary).toContainText("Unseen in fog");
  await page.getByLabel("Wind at this character").selectOption("sandstorm");
  await expect(summary).toContainText("Sandstorm");
  await expect(summary).not.toContainText("Unseen in fog");
  await page.getByLabel(/Flying in Strong Wind/).click();
  const warning = owner.getByText(/confirm landing on the sheet or resolve a fall before ending the turn/);
  await expect(warning).toBeVisible();
  await owner.getByLabel("Search actions for Rose").fill("fall");
  const quick = owner.getByRole("dialog", {name:"Quick action for Rose"});
  await quick.getByRole("option", {name:/^Resolve fall/}).click();
  await quick.getByLabel("Cause").selectOption("other");
  await quick.getByLabel("Feet fallen").fill("5");
  await quick.getByRole("button", {name:"Resolve landing"}).click();
  await expect(warning).toHaveCount(0);
  await expect(page.getByLabel(/Flying in Strong Wind/)).not.toBeChecked();
  const end = owner.getByRole("button", {name:"End Turn"});
  await end.click();
  await expect(end).toHaveCount(0);
});
