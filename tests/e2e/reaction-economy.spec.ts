import { expect, test } from "@playwright/test";

test("the shield bearer sees the cost before choosing Protection", async ({ page, request }) => {
  const base = "/api/rooms/reaction-cost";
  const start = await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2, 3].map(i => ({ participantId: `player-${i}`, initiative: 20 - i }))
  });
  expect(start.ok()).toBeTruthy();
  const { encounter } = await start.json();
  const attack = await request.post(
    base + "/sheet/player-1/rolls/attack?playerKey=player-1&attackId=unarmedStrike&turnId=" + encounter.turnId
  );
  expect(attack.ok()).toBeTruthy();
  const { roll } = await attack.json();
  const result = await request.post(base + `/rolls/${roll.id}/resolve?playerKey=dm&targetSheetId=player-2`);
  expect(result.ok()).toBeTruthy();
  await page.goto("/reaction-cost/player=player-3/sheet");
  const prompt = page.locator(".resolution-prompt-card");
  await expect(prompt).toContainText("Uses 1 Reaction");
  await prompt.getByRole("button", { name: /Use Protection/i }).click();
  await expect(prompt).toHaveCount(0);
});
