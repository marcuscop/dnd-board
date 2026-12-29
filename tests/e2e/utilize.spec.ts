import { expect, test, type APIRequestContext } from "@playwright/test";

async function prepare(request: APIRequestContext, actor: string, tool: string) {
  for (const item of ["oil", tool]) {
    expect((await request.post(actor + "/inventory?playerKey=dm", {data:{action:"grant", item}})).ok()).toBeTruthy();
  }
  const {sheet} = await (await request.get(actor + "?playerKey=dm")).json();
  const oil = sheet.equipment.find((i: {definitionId:string}) => i.definitionId === "oil");
  expect((await request.post(actor + "/pour-oil?playerKey=player-1", {
    data: {item:oil.id, quantity:1, location:"West gate", feet:5, confirmed:true}
  })).ok()).toBeTruthy();
}

test("review an Oil ignition check from the card and identify a sample on the sheet", async ({page, context, request}) => {
  const base = "/api/rooms/alchemy";
  const actor = base + "/sheet/player-1";
  await prepare(request, actor, "alchemistsSupplies");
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

test("review food inspection without revealing the answer or selecting an Oil square", async ({page, context, request}) => {
  const base = "/api/rooms/samples";
  const actor = base + "/sheet/player-1";
  await prepare(request, actor, "cooksUtensils");
  await request.post(base + "/action-policy?playerKey=dm&policy=adjudication");
  const dm = await context.newPage();
  await dm.goto("/samples/player=dm/sheet");
  await page.goto("/samples/player=player-1/sheet");
  await page.getByLabel("Search actions for Rose").fill("detect spoiled");
  const quick = page.getByRole("dialog", {name:"Quick action for Rose"});
  await quick.getByRole("option", {name:/^Utilize · Cook/}).click();
  await expect(quick.getByText(/Success improves flavor only/)).toBeVisible();
  await quick.getByLabel("Tool task").selectOption("1");
  await expect(quick.getByLabel("Fire target")).toHaveCount(0);
  await expect(quick.getByText(/Failure is inconclusive/)).toBeVisible();
  const send = quick.getByRole("button", {name:/Send to DM · Detect spoiled or poisoned food/});
  await quick.getByLabel(/Confirm access/).check();
  await expect(send).toBeDisabled();
  await quick.getByLabel("Public sample name").fill("Stew");
  await quick.getByLabel(/Confirm access/).check();
  await send.click();
  const review = dm.getByRole("article", {name:"Pending action"});
  await expect(review).toContainText("Detect spoiled or poisoned food · Stew");
  await expect(review).toContainText("Wisdom DC 15");
  await review.getByRole("button", {name:"Approve"}).click();
  await expect(review).toHaveCount(0);
});
