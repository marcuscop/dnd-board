import { expect, test } from "@playwright/test";

test("review ignition on a named square and confirm a minute for another fire", async ({page, context, request}) => {
  const base = "/api/rooms/tinderbox";
  const actor = base + "/sheet/player-1";
  for (const item of ["oil", "tinderbox"]) {
    expect((await request.post(actor + "/inventory?playerKey=dm", {
      data: {action: "grant", item}
    })).ok()).toBeTruthy();
  }
  const {sheet} = await (await request.get(actor + "?playerKey=dm")).json();
  const oil = sheet.equipment.find((i: {definitionId:string}) => i.definitionId === "oil");
  expect((await request.post(actor + "/pour-oil?playerKey=player-1", {
    data: {item:oil.id, quantity:1, location:"East gate", feet:5, confirmed:true}
  })).ok()).toBeTruthy();
  await request.post(base + "/action-policy?playerKey=dm&policy=adjudication");
  const dm = await context.newPage();
  await dm.goto("/tinderbox/player=dm/sheet");
  await page.goto("/tinderbox/player=player-1/sheet");
  await page.getByLabel("Search actions for Rose").fill("tinderbox");
  const quick = page.getByRole("dialog", {name: "Quick action for Rose"});
  await quick.getByRole("option", {name: /^Tinderbox/}).click();
  await expect(quick.getByLabel("Fire target").locator("option:checked")).toHaveText("Ground Oil · East gate");
  const send = quick.getByRole("button", {name:/Send to DM · Light · Bonus Action/});
  await expect(send).toBeDisabled();
  await quick.getByLabel(/Confirm reach/).check();
  await send.click();
  const review = dm.getByRole("article", {name:"Pending action"});
  await expect(review).toContainText("Tinderbox · Light ground Oil · East gate · Bonus Action");
  await review.getByRole("button", {name:"Approve"}).click();
  await expect(review).toHaveCount(0);
  await page.reload();
  await page.getByRole("button", {name:"Open Rose"}).click();
  await page.locator("summary").filter({hasText:/^Ground Oil/}).click();
  await expect(page.getByText("East gate · Lit", {exact:true})).toBeVisible();
  await page.locator("summary").filter({hasText:/^Tinderbox/}).click();
  await page.getByLabel("Fire target").selectOption("other");
  await page.getByLabel("Public fire name").fill("Campfire");
  await page.getByLabel("Elapsed seconds").fill("59");
  await page.getByLabel(/one minute of uninterrupted work/).check();
  const finish = page.getByRole("button", {name:/Send to DM · Finish fire/});
  await expect(finish).toBeDisabled();
  await page.getByLabel("Elapsed seconds").fill("60");
  await page.getByLabel(/one minute of uninterrupted work/).check();
  await finish.click();
  await expect(review).toContainText("Light fire · Campfire · 1 minute");
  await review.getByRole("button", {name:"Approve"}).click();
  await expect(review).toHaveCount(0);

  await request.post(base + "/action-policy?playerKey=dm&policy=automatic");
  expect((await request.post(base + "/encounter?playerKey=dm", {
    data:[{participantId:"player-1", initiative:15}]
  })).ok()).toBeTruthy();
  await page.reload();
  const search = page.getByLabel("Search actions for Rose");
  await search.fill("tinderbox");
  await quick.getByRole("option", {name: /^Tinderbox/}).click();
  await quick.getByLabel("Fire target").selectOption("other");
  await quick.getByLabel("Public fire name").fill("Signal fire");
  await quick.getByLabel(/Confirm reach/).check();
  await quick.getByRole("button", {name:/Begin kindling/}).click();
  const badge = page.locator(".condition-pill").filter({hasText:"Kindling · Signal fire"});
  await expect(badge).toContainText("10 turns left");
  await page.reload();
  await expect(badge).toBeVisible();
  await search.fill("tinderbox");
  await quick.getByRole("option", {name: /^Tinderbox/}).click();
  await quick.getByRole("button", {name:"Stop kindling"}).click();
  await expect(badge).toHaveCount(0);
});
