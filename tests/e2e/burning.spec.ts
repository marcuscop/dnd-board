import { expect, test } from "@playwright/test";

test("the DM confirms ignition and reviews rolling on the ground from a player's quick bar", async ({page, context, request}) => {
  const base = "/api/rooms/burning";
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=approval")).ok()).toBeTruthy();
  const dm = await context.newPage();
  await dm.goto("/burning/player=dm/sheet");
  await page.goto("/burning/player=player-1/sheet");
  await dm.getByRole("button", { name: "Open Rose" }).click();
  const sheet = dm.getByLabel("Rose character sheet");
  await sheet.getByRole("button", { name: "Confirm ignition" }).click();
  const card = page.locator('[data-roll-drop-sheet-id="player-1"]');
  const badge = card.locator(".condition-pill").filter({hasText: "Burning · 1d4 Fire"});
  await expect(badge).toBeVisible();
  await dm.keyboard.press("Escape");
  await expect(sheet).toHaveCount(0);
  expect((await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  })).ok()).toBeTruthy();
  await expect(card).toContainText(/HP 3[6-9]\/40/);
  await page.getByLabel("Search actions for Rose").fill("burn");
  const quick = page.getByRole("dialog", {name: "Quick action for Rose"});
  await quick.getByRole("option", {name: /^Extinguish self/}).click();
  const submit = quick.getByRole("button", {name: /Propose extinguishing/});
  await expect(submit).toBeDisabled();
  await quick.getByLabel(/I can roll/).check();
  await submit.click();
  const proposal = dm.getByRole("article", {name: "Pending action"});
  await expect(proposal).toContainText("remain Prone");
  await expect(badge).toBeVisible();
  await proposal.getByRole("button", {name: "Approve"}).click();
  await expect(badge).toHaveCount(0);
  await expect(card).toContainText("Prone");
});

test("a spent Action hides Extinguish self", async ({page, request}) => {
  const base = "/api/rooms/burning-spent";
  const rose = base + "/sheet/player-1";
  const start = await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({participantId: "player-" + i, initiative: 20 - i}))
  });
  const {turnId} = (await start.json()).encounter;
  expect((await request.post(rose + "/burning?playerKey=dm&active=true")).ok()).toBeTruthy();
  expect((await request.post(rose + "/dodge", {params: {playerKey: "player-1", turnId}})).ok()).toBeTruthy();
  await page.goto("/burning-spent/player=player-1/sheet");
  await expect(page.locator(".condition-pill").filter({hasText: "Burning"})).toBeVisible();
  await page.getByLabel("Search actions for Rose").fill("extinguish");
  await expect(page.getByRole("option", {name: /^Extinguish self/})).toHaveCount(0);
});
