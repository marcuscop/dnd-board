import { expect, test } from "@playwright/test";

test("review an Oil ignition check from the card and identify a sample on the sheet", async ({page, context, request}) => {
  const base = "/api/rooms/alchemy";
  const actor = base + "/sheet/player-1";
  for (const item of ["oil", "alchemistsSupplies"]) {
    expect((await request.post(actor + "/inventory?playerKey=dm", {data:{action:"grant", item}})).ok()).toBeTruthy();
  }
  const {sheet} = await (await request.get(actor + "?playerKey=dm")).json();
  const oil = sheet.equipment.find((i: {definitionId:string}) => i.definitionId === "oil");
  expect((await request.post(actor + "/pour-oil?playerKey=player-1", {
    data: {item:oil.id, quantity:1, location:"West gate", feet:5, confirmed:true}
  })).ok()).toBeTruthy();
  await request.post(base + "/action-policy?playerKey=dm&policy=adjudication");
  const dm = await context.newPage();
  await dm.goto("/alchemy/player=dm/sheet");
  await page.goto("/alchemy/player=player-1/sheet");
  await page.getByLabel("Search actions for Rose").fill("start a fire");
  const quick = page.getByRole("dialog", {name:"Quick action for Rose"});
  await quick.getByRole("option", {name:/^Utilize · Alchemist/}).click();
  await quick.getByLabel("Applicable skill").selectOption("arcana");
  await quick.getByLabel("Alchemy task").selectOption("1");
  await quick.getByLabel("Fire target").selectOption({label:"Ground Oil · West gate"});
  const send = quick.getByRole("button", {name:/Send to DM · Start a fire/});
  await expect(send).toBeDisabled();
  await quick.getByLabel(/Confirm access/).check();
  await send.click();
  const review = dm.getByRole("article", {name:"Pending action"});
  await expect(review).toContainText("Start a fire · Ground Oil · West gate");
  await expect(review).toContainText("Intelligence + Arcana DC 15");
  await review.getByRole("button", {name:"Approve"}).click();
  await expect(review).toHaveCount(0);
  await page.reload();
  await page.getByRole("button", {name:"Open Rose"}).click();
  await page.locator("summary").filter({hasText:/^Ground Oil/}).click();
  await expect(page.getByText("West gate · Lit", {exact:true})).toBeVisible();
  await page.getByLabel("Tool for checks").selectOption("alchemistsSupplies");
  await page.getByLabel("Public sample name").fill("Green vial");
  await page.getByLabel(/Confirm access, free hand, materials/).check();
  await page.getByRole("button",{name:/Send to DM · Identify a substance/}).click();
  await expect(review).toContainText("Identify a substance · Green vial");
  await review.getByRole("button", {name:"Approve"}).click();
  await expect(review).toHaveCount(0);
});
