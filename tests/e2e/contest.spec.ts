import { expect, test } from "@playwright/test";

test("each contestant owns their Lucky prompt until the contest resolves", async ({page, context, request}) => {
  const base = "/api/rooms/contest";
  const defender = await context.newPage();
  await page.goto("/contest/player=player-1/sheet");
  await defender.goto("/contest/player=player-2/sheet");
  const source = page.locator(".resolution-prompt-card");
  const target = defender.locator(".resolution-prompt-card");
  const action = await request.post(base + "/sheet/player-1/resources/superiorityDice/rolls/grapplingStrike?playerKey=player-1");
  expect(action.ok()).toBeTruthy();
  const { roll } = await action.json();
  const result = await request.post(base + "/rolls/" + roll.id + "/resolve?playerKey=dm&targetSheetId=player-2");
  expect(result.ok()).toBeTruthy();
  const { prompt } = await result.json();
  await expect(source).toContainText("Athletics");
  await expect(source).toContainText(`d20 · ${prompt.pendingRoll.dice[0]} · Total ${prompt.pendingRoll.total}`);
  await expect(target).toHaveCount(0);
  await source.getByRole("button", {name: "Decline"}).click();
  await expect(source).toHaveCount(0);
  await expect(target).toContainText("Acrobatics");
  await defender.reload();
  await expect(target).toContainText("Lucky");
  await expect(target).toContainText(/d20 · [0-9]+ · Total/);
  await target.getByRole("button", {name: /Use Lucky/}).click();
  await expect(target).toHaveCount(0);
  await expect(defender.locator(".roll-log-row").filter({hasText: "Acrobatics"}).first()).toBeVisible();
  await expect(source).toHaveCount(0);
});
