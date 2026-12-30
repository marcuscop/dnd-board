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
  await player.getByRole("button", {name:"Open Rose"}).click();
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

  const base = "/api/rooms/rain";
  expect((await request.post(base + "/sheet/player-1/inventory?playerKey=dm",
    {data: {action: "grant", item: "navigatorsTools"}})).ok()).toBeTruthy();
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=approval")).ok()).toBeTruthy();
  await player.reload();
  await player.getByRole("button", {name:"Open Rose"}).click();
  await player.getByLabel("Tool for checks").selectOption("navigatorsTools");
  await player.getByLabel("Skill for checks").selectOption("perception");
  await player.getByLabel(/Looking into a Lightly Obscured space/).check();
  await player.getByLabel("Public course name").fill("Coastal passage");
  await player.getByLabel(/Confirm access, free hand, materials/).check();
  const proposed = player.waitForResponse(r => r.url().includes("/rolls/ability-check?"));
  await player.locator(".tool-tasks").getByRole("button", {name:/Send to DM/}).click();
  expect((await (await proposed).json()).proposal.label).toContain("Lightly Obscured");
});
