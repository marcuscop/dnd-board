import { expect, test } from "@playwright/test";

test("cast a flying Dash from the sheet, repeat from Quick Search and end Concentration", async ({page, request}) => {
  const base = "/api/rooms/spell-movement";
  const start = await request.post(base + "/encounter?playerKey=dm", {data: [
    {participantId:"player-1", initiative:20}, {participantId:"player-2", initiative:10}
  ]});
  let {encounter} = await start.json();
  await page.goto("/spell-movement/player=player-1/sheet");
  const open = page.getByRole("button", {name:"Open Merlin"});
  await open.click();
  await page.getByRole("button", {name:"Cast Expeditious Retreat"}).click();
  const quick = page.getByRole("dialog", {name:"Quick action for Merlin"});
  const submit = quick.getByRole("button", {name:"Declare action"});
  await expect(quick).toContainText("Dash immediately");
  await expect(submit).toBeDisabled();
  await quick.getByLabel("Dash speed").selectOption("fly");
  await quick.getByLabel(/I confirm the verbal/).check();
  await submit.click();
  const movement = page.getByRole("region", {name:"Movement", exact:true});
  await expect(movement).toContainText("Dash +50 ft");
  const bonus = movement.getByRole("button", {name:"Dash · Bonus Action"});
  await expect(bonus).toBeDisabled();
  for (let i = 0; i < 2; i++) {
    const next = await request.post(base + "/encounter/advance?playerKey=dm&turnId=" + encounter.turnId);
    ({encounter} = await next.json());
  }
  await page.reload();
  await page.getByLabel("Search actions for Merlin").fill("dash");
  await quick.getByRole("option", {name:/Dash · Bonus Action/}).click();
  await submit.click();
  await expect(quick).toHaveCount(0);
  await open.click();
  await expect(movement).toContainText("Dash +30 ft");
  await page.getByRole("button", {name:"End Concentration…"}).click();
  await quick.getByRole("button", {name:"End Concentration"}).click();
  await expect(quick).toHaveCount(0);
  await expect(bonus).toHaveCount(0);
  await expect(movement).toContainText("Dash +30 ft");
});
