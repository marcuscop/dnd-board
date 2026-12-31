import { expect, test } from "@playwright/test";

test("protected descent resumes across rounds and ends for one creature", async ({page, request}) => {
  const base = "/api/rooms/timed-fall";
  const start = await request.post(base + "/encounter?playerKey=dm", {data: [
    {participantId:"player-1", initiative:20}, {participantId:"player-2", initiative:10}
  ]});
  let {encounter} = await start.json();
  for (const actor of ["player-1", "player-2"]) {
    expect((await request.post(base + "/sheet/" + actor + "/conditions/featherFall?playerKey=dm&active=true")).ok()).toBeTruthy();
  }
  await page.goto("/timed-fall/player=player-1/sheet");
  await page.getByLabel("Search actions for Scout").fill("feather fall");
  const quick = page.getByRole("dialog", {name:"Quick action for Scout"});
  await quick.getByRole("option", {name:/Protected descent/}).click();
  await quick.getByLabel("Cause").selectOption("other");
  await quick.getByLabel("Distance to landing").fill("601");
  await expect(quick).toContainText("expires before landing");
  await quick.getByLabel("Distance to landing").fill("95");
  await quick.getByRole("button", {name:"Begin descent"}).click();
  await expect(quick).toHaveCount(0);
  await page.reload();
  await page.getByRole("button", {name:"Open Scout"}).click();
  const summary = page.locator("summary").filter({hasText:"Resolve fall"});
  await expect(summary).toContainText("35 ft remaining");
  for (let i = 0; i < 2; i++) {
    const next = await request.post(base + "/encounter/advance?playerKey=dm&turnId=" + encounter.turnId);
    ({encounter} = await next.json());
  }
  await expect(summary).not.toContainText("protection");
  const second = await request.get(base + "/sheet/player-2?playerKey=dm");
  expect((await second.json()).sheet.descent.rounds).toBe(9);
});
