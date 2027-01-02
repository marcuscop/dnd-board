import { expect, test } from "@playwright/test";

test("Fear requires a paid Dash and separate movement or a DM route ruling", async ({page, request}) => {
  const base = "/api/rooms/compulsory-dash";
  const cast = await request.post(base + "/sheet/player-1/spells/fear/rolls/effect", {params:{
    playerKey:"player-1", spellSlotLevel:3, targets:JSON.stringify(["player-2"])
  }});
  expect(cast.ok()).toBeTruthy();
  await page.goto("/compulsory-dash/player=player-2/sheet");
  await page.getByRole("button", {name:"Fail without rolling"}).click();
  await expect(page.getByRole("button", {name:"Fail without rolling"})).toHaveCount(0);
  await page.getByRole("button", {name:"Open Grunt 1"}).click();
  const club = page.locator(".equipment-row").filter({hasText:"Club"}).locator("select");
  await expect(club).toHaveValue("carried");
  await club.selectOption("mainHand");
  await expect(club).toHaveValue("mainHand");
  await page.getByRole("button", {name:"Back to sheets"}).click();
  const start = await request.post(base + "/encounter?playerKey=dm", {data: [
    {participantId:"player-2", initiative:20}, {participantId:"player-1", initiative:10}
  ]});
  const {encounter} = await start.json();
  await page.reload();
  const end = page.getByRole("button", {name:"End Turn"});
  const route = page.getByLabel("Escape route");
  await expect(page.getByRole("region", {name:"Compulsory movement"})).toContainText("Merlin");
  await expect(end).toBeDisabled();
  await expect(route.locator("option[value=blocked]")).toHaveCount(0);
  await page.getByLabel("Search actions for Grunt 1").fill("flee");
  const quick = page.getByRole("dialog", {name:"Quick action for Grunt 1"});
  await quick.getByRole("option", {name:/Dash to flee/}).click();
  await quick.getByRole("button", {name:"Declare action"}).click();
  await expect(quick).toHaveCount(0);
  await expect(route.locator("option[value=fled]")).toHaveJSProperty("disabled", true);
  expect((await request.post(base + "/sheet/player-2/travel", {params:{
    playerKey:"player-2", turnId:encounter.turnId, step:"move", feet:40, spent:0
  }})).ok()).toBeTruthy();
  // Travel returns before the updated sheet necessarily reaches this browser.
  await expect(route.locator("option[value=fled]")).toHaveJSProperty("disabled", false);
  await route.selectOption("fled");
  await expect(route).toHaveValue("fled");
  const sight = page.getByLabel("Line of sight to Merlin");
  await expect(end).toBeDisabled();
  await sight.selectOption("false");
  await expect(end).toBeEnabled();
  expect((await request.post(base + "/sheet/player-2/travel", {params:{
    playerKey:"player-2", turnId:encounter.turnId, step:"move", feet:5, spent:40
  }})).ok()).toBeTruthy();
  await expect(sight).toHaveValue("");
  await expect(route).toHaveValue("");
  await expect(end).toBeDisabled();
  await route.selectOption("fled");
  await sight.selectOption("true");
  await end.click();
  await expect(route).toHaveCount(0);
  const dm = await page.context().newPage();
  await dm.goto("/compulsory-dash/player=dm/sheet");
  const dmEnd = dm.getByRole("button", {name:"End Turn"});
  await dmEnd.click();
  await dm.getByLabel("Escape route").selectOption("blocked");
  await dm.getByLabel("Line of sight to Merlin").selectOption("false");
  await dmEnd.click();
  await page.getByRole("button", {name:"Fail without rolling"}).click();
  await expect(page.getByRole("button", {name:"Fail without rolling"})).toHaveCount(0);
  await expect(route).toHaveCount(0);
  await page.getByRole("button", {name:"Open Grunt 1"}).click();
  await expect(club).toHaveValue("mainHand");
});
