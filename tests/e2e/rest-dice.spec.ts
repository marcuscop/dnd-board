import { expect, test } from "@playwright/test";

test("owner and DM see the same die choices through reload and handoff", async ({ page, context, request }) => {
  const player = await context.newPage();
  expect((await request.post("/api/rooms/rest-dice/sheet/player-1/hp?playerKey=dm", { data: { current: 5 } })).ok()).toBeTruthy();
  await page.goto("/rest-dice/player=dm/sheet");
  await player.goto("/rest-dice/player=player-1/sheet");
  await page.getByRole("button", { name: "Short Rest", exact: true }).click();
  await page.getByLabel("Choose one Hit Die at a time").check();
  await page.getByRole("button", { name: "Complete Rest" }).click();
  const owner = player.getByRole("region", { name: "Hit Dice for Rose" });
  await expect(page.getByRole("region", { name: "Hit Dice for Rose" })).toBeVisible();
  await owner.getByRole("button", { name: /Roll d10 · 5 left/ }).click();
  await expect(owner).toContainText("HP restored");
  await expect(page.getByRole("button", { name: /Roll d10 · 4 left/ })).toBeVisible();
  await player.reload();
  await expect(owner).toContainText("HP restored");
  await owner.getByRole("button", { name: "Finish spending" }).click();
  await expect(player.getByRole("dialog")).toHaveCount(0);
  await page.getByRole("region", { name: "Hit Dice for Guard" }).getByRole("button", { name: "Skip Hit Dice" }).click();
  await expect(player.getByRole("img", { name: /Short Rests .*1 taken/ })).toBeVisible();
  await expect(player.locator('[data-roll-drop-sheet-id="player-1"]')).not.toContainText("HP 5/40");
});
