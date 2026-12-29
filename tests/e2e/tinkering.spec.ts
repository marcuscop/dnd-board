import { expect, test } from "@playwright/test";

test("approve a Tiny creation, give it away and advance the remaining timer", async ({page, context, request}) => {
  const base = "/api/rooms/tinkering";
  const actor = base + "/sheet/player-1";
  expect((await request.post(actor + "/inventory?playerKey=dm", {
    data:{action:"grant", item:"tinkersTools"}
  })).ok()).toBeTruthy();
  await request.post(base + "/action-policy?playerKey=dm&policy=adjudication");
  const dm = await context.newPage();
  await dm.goto("/tinkering/player=dm/sheet");
  await page.goto("/tinkering/player=player-1/sheet");
  await page.getByLabel("Search actions for Rose").fill("assemble a tiny");
  const quick = page.getByRole("dialog", {name:"Quick action for Rose"});
  await quick.getByRole("option", {name:/^Utilize · Tinker/}).click();
  await quick.getByLabel("Applicable skill").selectOption("sleightOfHand");
  const send = quick.getByRole("button", {name:/Send to DM · Assemble a Tiny/});
  await quick.getByLabel("Public Tiny item name").fill("Wire hook");
  await expect(send).toBeDisabled();
  await quick.getByLabel(/Confirm available scrap/).check();
  await send.click();
  const review = dm.getByRole("article", {name:"Pending action"});
  await expect(review).toContainText("Wire hook");
  await expect(review).toContainText("DC 20");
  await review.getByRole("button", {name:"Approve"}).click();
  await expect(page.getByText("Tiny scrap · Wire hook · 60s left", {exact:true})).toBeVisible();
  await page.getByRole("button", {name:"Open Rose"}).click();
  const inventory = page.locator(".inventory");
  await expect(inventory.getByLabel("Elapsed seconds")).toHaveCount(0);
  await inventory.locator("div").filter({has:page.getByText(/Falls apart in 60s/)}).last()
    .getByRole("button", {name:"Give", exact:true}).click();
  await inventory.getByLabel("Give to").selectOption("player-2");
  await inventory.getByRole("button", {name:"Confirm gift"}).click();
  await expect(inventory.getByText(/Falls apart in/)).toHaveCount(0);
  await dm.getByRole("button", {name:"Open Guard"}).click();
  const timer = dm.getByLabel("Elapsed seconds");
  await timer.fill("59");
  await dm.getByRole("button", {name:"Advance item timer"}).click();
  await expect(dm.getByText("Falls apart in 1s", {exact:true})).toBeVisible();
  await timer.fill("1");
  await dm.getByRole("button", {name:"Advance item timer"}).click();
  await expect(timer).toHaveCount(0);
  await expect(dm.getByText(/Wire hook · Fell apart/).first()).toBeVisible();
});
