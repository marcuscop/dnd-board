import { expect, test } from "@playwright/test";

test("the DM tracks air independently of submersion and restores only suffocation levels", async ({ page, request, context }) => {
  const base = "/api/rooms/breathing";
  expect((await request.post(base + "/sheet/player-1/exhaustion?playerKey=dm&level=1")).ok()).toBeTruthy();
  const player = await context.newPage();
  await player.goto("/breathing/player=player-1/sheet");
  await page.goto("/breathing/player=dm/sheet");
  await page.getByRole("button", { name: "Open Rose" }).click();
  await page.locator("summary").filter({ hasText: /^Breathing/ }).click();
  const air = page.getByRole("group", { name: "Air supply" });
  await air.getByRole("button", { name: "Hold breath" }).click();
  const card = player.locator('[data-roll-drop-sheet-id="player-1"]');
  await expect(card).toContainText("Holding breath · 10 rounds left");
  await expect(page.getByRole("checkbox", { name: "Underwater" })).not.toBeChecked();
  await air.getByLabel("Elapsed rounds").fill("9");
  await air.getByRole("button", { name: "Advance time" }).click();
  await expect(card).toContainText("Holding breath · 1 round left");
  const start = await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  });
  const { turnId } = (await start.json()).encounter;
  await expect(air.getByLabel("Elapsed rounds")).toHaveCount(0);
  await air.getByRole("button", { name: "Choking now" }).click();
  await expect(card).toContainText("Suffocating");
  expect((await request.post(base + "/encounter/advance", { params: { playerKey: "dm", turnId } })).ok()).toBeTruthy();
  await expect(card).toContainText("1 Exhaustion from suffocation");
  await player.reload();
  await player.getByRole("button", { name: "Open Rose" }).click();
  const sheet = player.getByLabel("Rose character sheet");
  await expect(sheet).toContainText("1 Exhaustion from suffocation");
  await expect(sheet.getByRole("button", { name: "Restore air" })).toHaveCount(0);
  await air.getByRole("button", { name: "Restore air" }).click();
  await expect(sheet).not.toContainText("Suffocating");
  await expect(sheet.getByText("Exhaustion", { exact: true }).locator("..").locator("strong")).toHaveText("1");
});
