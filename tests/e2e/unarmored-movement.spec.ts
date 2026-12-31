import { expect, test } from "@playwright/test";

test("Shield changes current Speed and the next Dash while preserving movement granted", async ({page, request}) => {
  const base = "/api/rooms/unarmored-movement";
  expect((await request.post(base + "/encounter?playerKey=dm", {
    data: [{participantId:"player-1", initiative:20}]
  })).ok()).toBeTruthy();
  await page.goto("/unarmored-movement/player=player-1/sheet");
  const open = page.getByRole("button", {name:"Open Scout"});
  await open.click();
  const movement = page.getByRole("region", {name:"Movement", exact:true});
  await expect(movement).toContainText("Speed 45 ft");
  await expect(page.getByText(/Unarmored Movement · \+15 ft before/)).toBeVisible();
  await movement.getByRole("button", {name:"Dash", exact:true}).click();
  await expect(movement).toContainText("Dash +45 ft");
  const shield = page.locator(".equipment-row").filter({hasText:"Shield"}).getByRole("combobox");
  await shield.selectOption("offHand");
  await expect(movement).toContainText("Speed 30 ft · Dash +45 ft");
  await expect(page.getByText(/Unarmored Movement · \+15 ft inactive/)).toBeVisible();
  await page.reload();
  await page.getByLabel("Search actions for Scout").fill("step of the wind");
  const quick = page.getByRole("dialog", {name:"Quick action for Scout"});
  await quick.getByRole("option", {name:/Step of the Wind/}).click();
  await quick.getByRole("button", {name:"Dash +30 ft"}).click();
  await open.click();
  await expect(movement).toContainText("Speed 30 ft · Dash +75 ft");
  await shield.selectOption("carried");
  await expect(movement).toContainText("Speed 45 ft · Dash +75 ft");
});
