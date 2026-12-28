import { expect, test } from "@playwright/test";

test("select the wearer by card, approve the modification and transfer the pair", async ({page, context, request}) => {
  const base = "/api/rooms/footwear";
  const actor = base + "/sheet/player-1";
  expect((await request.post(actor + "/inventory?playerKey=dm", {
    data:{action:"grant", item:"cobblersTools"}
  })).ok()).toBeTruthy();
  await request.post(base + "/action-policy?playerKey=dm&policy=adjudication");
  const dm = await context.newPage();
  await dm.goto("/footwear/player=dm/sheet");
  await page.goto("/footwear/player=player-1/sheet");
  await page.getByLabel("Search actions for Rose").fill("modify footwear");
  const quick = page.getByRole("dialog", {name:"Quick action for Rose"});
  await quick.getByRole("option", {name:/^Utilize · Cobbler/}).click();
  const send = quick.getByRole("button", {name:/Send to DM · Modify footwear/});
  await expect(send).toBeDisabled();
  await page.getByRole("button", {name:"Target Guard"}).click();
  await expect(quick.getByRole("combobox", {name:"Wearer"})).toHaveValue("player-2");
  await quick.getByLabel("Public footwear name").fill("Red boots");
  await quick.getByLabel(/Confirm access/).check();
  await send.click();
  const review = dm.getByRole("article", {name:"Pending action"});
  await expect(review).toContainText("Red boots · Worn by Guard");
  await review.getByRole("button", {name:"Approve"}).click();
  await expect(review).toHaveCount(0);
  await expect(dm.getByText("Red boots · Acrobatics Advantage", {exact:true})).toBeVisible();
  await dm.getByRole("button", {name:"Open Guard"}).click();
  await dm.getByLabel("New wearer").selectOption("player-1");
  await dm.getByRole("button", {name:"Transfer footwear"}).click();
  await expect(dm.getByLabel("New wearer")).toHaveCount(0);
  const check = actor + "/rolls/ability-check?playerKey=player-1&ability=dexterity&skill=acrobatics";
  const first = await (await request.post(check)).json();
  expect(first.roll.label).toContain("Modified footwear");
  expect(first.roll.dice).toHaveLength(2);
  await expect(page.getByText("Red boots · Acrobatics Advantage", {exact:true})).toHaveCount(0);
  expect((await (await request.post(check)).json()).roll.dice).toHaveLength(1);
});
