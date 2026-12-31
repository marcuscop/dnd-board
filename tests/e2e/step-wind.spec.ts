import { expect, test } from "@playwright/test";

test("Step selects a willing passenger by card and doubles jumps after review", async ({page, context, request}) => {
  const base = "/api/rooms/step-wind";
  expect((await request.post(base + "/encounter?playerKey=dm", {data: [
    {participantId:"player-1", initiative:20}, {participantId:"player-2", initiative:10}
  ]})).ok()).toBeTruthy();
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=adjudication")).ok()).toBeTruthy();
  const dm = await context.newPage();
  await dm.goto("/step-wind/player=dm/sheet");
  await page.goto("/step-wind/player=player-1/sheet");
  const search = page.getByLabel("Search actions for Scout");
  const quick = page.getByRole("dialog", {name:"Quick action for Scout"});
  await search.fill("step of the wind");
  await quick.getByRole("option", {name:/Step of the Wind/}).click();
  await quick.getByLabel(/Spend 1 Focus/).check();
  await page.getByRole("button", {name:"Target Marina"}).click();
  await quick.getByLabel(/Marina is willing/).check();
  await quick.getByRole("button", {name:/Send to DM/}).click();
  const proposal = dm.getByRole("article", {name:"Pending action"});
  await expect(proposal).toContainText("Move with Marina");
  await proposal.getByRole("button", {name:"Approve"}).click();
  await expect(page.getByText("Jump ×2")).toBeVisible();
  await page.reload();
  await search.fill("long jump");
  await quick.getByRole("option", {name:/^Long Jump/}).click();
  await expect(quick).toContainText("Strength limit 12 ft");
  await quick.getByLabel("Approach").selectOption("fresh");
  await expect(quick).toContainText("Strength limit 24 ft");
  await quick.getByLabel("Distance in feet").fill("24");
  await quick.getByRole("button", {name:"Long Jump", exact:true}).click();
  await page.getByRole("button", {name:"Open Scout"}).click();
  const movement = page.getByRole("region", {name:"Movement", exact:true});
  await expect(movement).toContainText("Traveling with Marina");
  await expect(movement).toContainText("34 ft spent");
});
