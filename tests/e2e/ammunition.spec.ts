import {expect, test} from "@playwright/test";

test("a player fires the last two arrows and the DM recovers one after combat", async ({page, request}) => {
  const base = "/api/rooms/ammunition";
  const start = await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({participantId: "player-" + i, initiative: 20 - i}))
  });
  expect(start.ok()).toBeTruthy();
  await page.goto("/ammunition/player=player-1/sheet");
  await expect(page.getByText("Round 1", {exact: true})).toBeVisible();
  const search = page.getByLabel("Search actions for Rose");
  const quick = page.getByRole("dialog", {name: "Quick action for Rose"});
  for (const n of [2, 1]) {
    await search.fill("shortbow");
    await quick.getByRole("option", {name:/Shortbow/}).click();
    await page.getByRole("button", {name:"Target Guard"}).click();
    await expect(quick.getByText("Arrows · " + n)).toBeVisible();
    await quick.getByLabel("Target distance (ft)").fill("10");
    const shot = page.waitForResponse(r => r.url().includes("/rolls/attack?"));
    await quick.getByRole("button", {name:/Confirm action/}).click();
    expect((await shot).ok()).toBeTruthy();
    await expect(quick).toHaveCount(0);
  }
  expect((await request.delete(base + "/encounter?playerKey=dm")).ok()).toBeTruthy();
  await page.goto("/ammunition/player=dm/sheet");
  await search.fill("recover ammunition");
  await quick.getByRole("option", {name:/Recover ammunition/}).click();
  await quick.getByLabel(/Spent 1 minute/).check();
  const recovered = page.waitForResponse(r => r.url().includes("/inventory?"));
  await quick.getByRole("button", {name:"Recover 1 of 1"}).click();
  expect((await recovered).ok()).toBeTruthy();
  await expect(quick).toHaveCount(0);
  await page.getByRole("button", {name:"Open Rose"}).click();
  await expect(page.locator(".attack-actions").filter({hasText:"Shortbow"})).toContainText("Arrows · 1");
});
