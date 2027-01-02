import { expect, test } from "@playwright/test";

test("DM precipitation changes passive and active Perception, with a separate sight check outside", async ({page, context, request}) => {
  const player = await context.newPage();
  await page.goto("/rain/player=dm/sheet");
  await player.goto("/rain/player=player-1/sheet");
  await page.getByRole("button", {name:"Open Rose"}).click();
  await page.locator("summary").filter({hasText:"Precipitation"}).click();
  const weather = page.getByLabel("Weather at this character");
  await weather.selectOption("snow");
  await expect(page.locator("summary").filter({hasText:"Precipitation"})).toContainText("Heavy snow");
  const quick = player.getByRole("dialog", {name:"Quick action for Rose"});
  async function open() {
    await player.getByLabel("Search actions for Rose").fill("perception");
    await quick.getByRole("option", {name:/^Perception/}).click();
  }
  async function roll() {
    const pending = player.waitForResponse(r => r.url().includes("/rolls/ability-check?"));
    await quick.locator(".quick-submit").click();
    return (await (await pending).json()).roll;
  }
  await open();
  await expect(quick).toContainText("Heavy snow");
  expect((await roll()).disadvantageSources).toEqual(["precipitation"]);
  await open();
  const hearing = quick.getByRole("checkbox", {name:/Requires hearing/});
  await expect(quick).toContainText("Passive Perception by sound 5");
  await hearing.check();
  const deaf = "/api/rooms/rain/sheet/player-1/conditions/deafened?playerKey=dm&active=";
  expect((await request.post(deaf + "true")).ok()).toBeTruthy();
  await expect(quick).toContainText("Automatic failure without rolling");
  const failed = await roll();
  expect(failed.testSucceeded).toBe(false);
  expect(failed.dice).toEqual([]);
  const card = player.locator('[data-roll-drop-sheet-id="player-1"] .roll-card').filter({hasText:"Automatic failure"});
  await expect(card.locator(".roll-failure")).toHaveText("Failure");
  await expect(card.locator(".die-badge")).toHaveCount(0);
  await player.getByRole("button", {name:"Open Rose"}).click();
  await expect(player.getByText(/Passive Perception still applies to other cues/)).toBeVisible();
  expect((await request.post(deaf + "false")).ok()).toBeTruthy();
  await expect(player.getByLabel(/Requires hearing/)).toHaveAccessibleName(/Passive Perception by sound 5/);
  await expect(player.locator("summary").filter({hasText:"Precipitation"})).toContainText("Lightly Obscured");
  await expect(player.getByLabel("Weather at this character")).toHaveCount(0);
  const passive = player.locator(".compact-list span").filter({hasText:/^Perception \d+$/});
  await expect(passive).toHaveText("Perception 5");
  await weather.selectOption("clear");
  await expect(passive).toHaveText("Perception 10");
  await player.reload();
  await open();
  await quick.getByLabel(/Looking into a Lightly Obscured space/).check();
  expect((await roll()).disadvantageSources).toEqual(["lightlyObscured"]);

  await open();
  await quick.getByLabel(/Requires sight/).check();
  const blind = "/api/rooms/rain/sheet/player-1/conditions/blinded?playerKey=dm&active=";
  expect((await request.post(blind + "true")).ok()).toBeTruthy();
  await expect(quick).toContainText("No visual Passive Perception");
  await quick.getByLabel("Check Blindsight", {exact:true}).check();
  await expect(quick.locator(".quick-submit")).toBeDisabled();
  await quick.getByLabel("Blindsight range (ft)").fill("10");
  await quick.getByLabel("Distance to subject (ft)").fill("10");
  await quick.getByLabel("Cover from observer").selectOption("total");
  await expect(quick).toContainText("Automatic failure without rolling");
  await quick.getByLabel("Cover from observer").selectOption("clear");
  await expect(quick).toContainText("Passive Perception by sight 10");
  expect((await roll()).dice).toHaveLength(1);
  await open();
  await quick.getByLabel(/Requires sight/).check();
  expect((await roll()).automaticCheckFailure).toBe(true);
  expect((await request.post(blind + "false")).ok()).toBeTruthy();

  const base = "/api/rooms/rain";
  expect((await request.post(base + "/sheet/player-1/inventory?playerKey=dm",
    {data: {action: "grant", item: "navigatorsTools"}})).ok()).toBeTruthy();
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=approval")).ok()).toBeTruthy();
  await player.reload();
  await player.getByRole("button", {name:"Open Rose"}).click();
  await player.getByLabel("Tool for checks").selectOption("navigatorsTools");
  await player.getByLabel("Skill for checks").selectOption("perception");
  await player.getByLabel(/Looking into a Lightly Obscured space/).check();
  await player.getByLabel(/Requires hearing/).check();
  await player.getByLabel("Public course name").fill("Coastal passage");
  await player.getByLabel(/Confirm access, free hand, materials/).check();
  const proposed = player.waitForResponse(r => r.url().includes("/rolls/ability-check?"));
  await player.locator(".tool-tasks").getByRole("button", {name:/Send to DM/}).click();
  const label = (await (await proposed).json()).proposal.label;
  expect(label).toContain("Lightly Obscured");
  expect(label).toContain("Requires hearing");
});
