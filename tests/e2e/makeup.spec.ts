import { expect, test } from "@playwright/test";

test("apply makeup by card and by sheet, confirming the chosen wearer", async ({page, context, request}) => {
  const base = "/api/rooms/makeup";
  const actor = base + "/sheet/player-1";
  expect((await request.post(actor + "/inventory?playerKey=dm", {
    data:{action:"grant", item:"disguiseKit"}
  })).ok()).toBeTruthy();
  await request.post(base + "/action-policy?playerKey=dm&policy=adjudication");
  const dm = await context.newPage();
  await dm.goto("/makeup/player=dm/sheet");
  await page.goto("/makeup/player=player-1/sheet");
  await page.getByLabel("Search actions for Rose").fill("makeup");
  const quick = page.getByRole("dialog", {name:"Quick action for Rose"});
  await quick.getByRole("option", {name:/^Utilize · Disguise Kit/}).click();
  const send = quick.getByRole("button", {name:/Send to DM · Apply makeup/});
  const wearer = quick.getByRole("combobox", {name:"Wearer"});
  const confirm = quick.getByLabel(/Confirm access to the wearer/);
  await quick.getByLabel("Public makeup label").fill("Stage paint");
  await confirm.check();
  await expect(send).toBeDisabled();
  await page.getByRole("button", {name:"Target Rose"}).click();
  await expect(wearer).toHaveValue("player-1");
  await confirm.check();
  await page.getByRole("button", {name:"Target Guard (player-2)"}).click();
  await expect(wearer).toHaveValue("player-2");
  await expect(wearer.locator("option:checked")).toHaveText("Guard (player-2)");
  await expect(confirm).not.toBeChecked();
  await expect(send).toBeDisabled();
  await confirm.check();
  await send.click();
  const review = dm.getByRole("article", {name:"Pending action"});
  const approve = review.getByRole("button", {name:"Approve"});
  await expect(review).toContainText("Stage paint · Wearer · Guard (player-2)");
  await expect(review).toContainText("Charisma DC 10");
  await approve.click();
  await expect(review).toHaveCount(0);
  await page.reload();
  await page.getByRole("button", {name:"Open Rose"}).click();
  await page.getByLabel("Tool for checks").selectOption("disguiseKit");
  await page.getByRole("combobox", {name:"Wearer"}).selectOption("player-1");
  await page.getByLabel("Public makeup label").fill("Festival");
  await page.getByLabel(/Confirm access to the wearer/).check();
  await page.getByRole("button", {name:/Send to DM · Apply makeup/}).click();
  await expect(review).toContainText("Festival · Wearer · Rose");
  await approve.click();
  await expect(review).toHaveCount(0);
});
