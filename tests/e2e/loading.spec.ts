import { expect, test } from "@playwright/test";

test("Quick Search reports Loading without spending the remaining attack", async ({page, request}) => {
  const base = "/api/rooms/loading";
  const start = await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({participantId: "player-" + i, initiative: 20 - i}))
  });
  const {turnId} = (await start.json()).encounter;
  const params = {playerKey: "player-1", turnId, targets: '["player-2"]'};
  expect((await request.post(base + "/sheet/player-1/rolls/attack", {
    params: {...params, attackId: "lightcrossbow", distanceFeet: 10}
  })).ok()).toBeTruthy();
  await page.goto("/loading/player=player-1/sheet");
  await page.getByLabel("Search actions for Rose").fill("crossbow");
  const quick = page.getByRole("dialog", {name: "Quick action for Rose"});
  await quick.getByRole("option", {name: /Light Crossbow/i}).click();
  await page.getByRole("button", {name: "Target Guard"}).click();
  await quick.getByLabel("Target distance (ft)").fill("10");
  await quick.getByRole("button", {name: /Confirm action/}).click();
  await expect(page.getByText(/Loading · already fired/).first()).toBeVisible();
  expect((await request.post(base + "/sheet/player-1/rolls/attack", {
    params: {...params, attackId: "unarmedStrike"}
  })).ok()).toBeTruthy();
});
