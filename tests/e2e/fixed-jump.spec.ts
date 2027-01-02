import { expect, test } from "@playwright/test";

test("fixed jumps share movement and keep separate turn uses across Quick Search and the sheet", async ({page, request}) => {
  const base = "/api/rooms/fixed-jump";
  expect((await request.post(base + "/encounter?playerKey=dm", {data:[
    {participantId:"player-1", initiative:20}, {participantId:"player-2", initiative:10}
  ]})).ok()).toBeTruthy();
  await page.goto("/fixed-jump/player=player-1/sheet");
  await page.getByLabel("Search actions for Scout").fill("springing");
  const quick = page.getByRole("dialog", {name:"Quick action for Scout"});
  await quick.getByRole("option", {name:/^Long Jump/}).click();
  await quick.getByLabel("Jump source").selectOption("springingBoots");
  await expect(quick.getByLabel("Approach")).toHaveCount(0);
  await quick.getByLabel("Distance in feet").fill("30");
  await expect(quick).toContainText("Cost 10 ft");
  await quick.getByLabel(/Difficult Terrain applies/).check();
  await expect(quick).toContainText("Cost 40 ft");
  await expect(quick.getByRole("button", {name:"Long Jump", exact:true})).toBeDisabled();
  await quick.getByLabel(/Difficult Terrain applies/).uncheck();
  await quick.getByRole("button", {name:"Long Jump", exact:true}).click();
  await expect(quick).toHaveCount(0);
  await page.reload();
  await page.getByRole("button", {name:"Open Scout"}).click();
  const movement = page.getByRole("region", {name:"Movement", exact:true});
  await movement.getByLabel("Movement choice").selectOption("high");
  const source = movement.getByLabel("Jump source");
  await expect(source.locator('option[value="springingBoots"]')).toHaveJSProperty("disabled", true);
  await source.selectOption("jumpSpell");
  await movement.getByLabel("Distance in feet").fill("25");
  await expect(movement).toContainText("Up to 30 ft for 10 ft");
  await movement.getByRole("button", {name:"High Jump", exact:true}).click();
  await expect(movement).toContainText("20 ft spent");
  await movement.getByLabel("Movement choice").selectOption("long");
  await expect(source.locator('option[value="jumpSpell"]')).toContainText("0/1");
  await source.selectOption("");
  await expect(movement.getByLabel("Approach")).toBeVisible();
});
