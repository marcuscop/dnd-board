import { expect, test } from "@playwright/test";

test("Acrobatic Movement records surface travel and reviews an unsupported stop", async ({page, context, request}) => {
  const base = "/api/rooms/acrobatic-movement";
  expect((await request.post(base + "/encounter?playerKey=dm", {data: [
    {participantId:"player-1", initiative:20}, {participantId:"player-2", initiative:10}
  ]})).ok()).toBeTruthy();
  await page.goto("/acrobatic-movement/player=player-1/sheet");
  await page.getByRole("button", {name:"Open Scout"}).click();
  const movement = page.getByRole("region", {name:"Movement", exact:true});
  await movement.getByLabel("Movement choice").selectOption("liquid");
  await expect(movement.getByRole("button", {name:"Cross liquid"})).toBeDisabled();
  await movement.getByLabel("End of movement").selectOption("supported");
  await movement.getByRole("button", {name:"Cross liquid"}).click();
  await expect(movement).toContainText("5 ft spent");
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=approval")).ok()).toBeTruthy();
  const dm = await context.newPage();
  await dm.goto("/acrobatic-movement/player=dm/sheet");
  await page.reload();
  await page.getByLabel("Search actions for Scout").fill("acrobatic movement");
  const quick = page.getByRole("dialog", {name:"Quick action for Scout"});
  await quick.getByRole("option", {name:/Move along a wall/}).click();
  await quick.getByLabel("Distance in feet").fill("15");
  await quick.getByLabel("End of movement").selectOption("fall");
  await quick.getByLabel("Feet fallen").fill("10");
  await quick.getByRole("combobox", {name:"Landing", exact:true}).selectOption("dry");
  await quick.getByRole("button", {name:"Send to DM"}).click();
  const proposal = dm.getByRole("article", {name:"Pending action"});
  await expect(proposal).toContainText("Along vertical surface 15 ft");
  await expect(proposal).toContainText("Fall 10 ft");
  await proposal.getByRole("button", {name:"Approve"}).click();
  await page.getByRole("button", {name:"Open Scout"}).click();
  await expect(movement).toContainText("20 ft spent");
  await expect(movement.getByLabel("Movement choice")).toHaveValue("stand");
});

test("Slow Fall shares one Reaction across sheet and Quick Search landings", async ({page, request}) => {
  const base = "/api/rooms/slow-fall";
  expect((await request.post(base + "/encounter?playerKey=dm", {data: [
    {participantId:"player-1", initiative:20}, {participantId:"player-2", initiative:10}
  ]})).ok()).toBeTruthy();
  await page.goto("/slow-fall/player=player-1/sheet");
  await page.getByLabel("Search actions for Scout").fill("slow fall");
  const quick = page.getByRole("dialog", {name:"Quick action for Scout"});
  await quick.getByRole("option", {name:/Resolve fall · Slow Fall/}).click();
  await quick.getByLabel("Cause").selectOption("other");
  await quick.getByRole("combobox", {name:"Landing", exact:true}).selectOption("slowLiquid");
  await expect(quick).toContainText("reduces damage by up to 50");
  const result = page.waitForResponse(r => r.url().includes("/fall?"));
  await quick.getByRole("button", {name:"Resolve landing"}).click();
  expect((await (await result).json()).roll.total).toBe(0);
  await page.reload();
  await page.getByRole("button", {name:"Open Scout"}).click();
  const movement = page.getByRole("region", {name:"Movement", exact:true});
  await movement.getByLabel("Movement choice").selectOption("vertical");
  await movement.getByLabel("End of movement").selectOption("fall");
  for (const choice of ["slowDry", "slowLiquid", "athletics", "acrobatics"]) {
    await expect(movement.locator(`option[value="${choice}"]`)).toHaveJSProperty("disabled", true);
  }
});
