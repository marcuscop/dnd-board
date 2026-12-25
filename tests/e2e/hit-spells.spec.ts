import { expect, test } from "@playwright/test";

test("a Paladin chooses payment on the hit and sees both damage rolls resolve", async ({ page, request }) => {
  const base = "/api/rooms/smite";
  // A natural 1 still misses, even with the fixture's high attack bonus.
  for (let attempt = 0; attempt < 6; attempt++) {
    const attack = await request.post(base + "/sheet/player-1/rolls/attack?playerKey=player-1&attackId=blade");
    const { roll } = await attack.json();
    const result = await request.post(base + "/rolls/" + roll.id + "/resolve?playerKey=dm&targetSheetId=player-2");
    expect(result.ok()).toBeTruthy();
    if ((await result.json()).prompt) break;
  }
  await page.goto("/smite/player=player-1/sheet");
  const prompt = page.locator(".resolution-prompt-card");
  await expect(prompt).toContainText("Divine Smite");
  await expect(prompt.getByRole("button", { name: "Level 2 slot" })).toBeVisible();
  const resolved = page.waitForResponse(r => new URL(r.url()).pathname.endsWith("/respond"));
  await prompt.getByRole("button", { name: /Free cast/ }).click();
  const { resolution } = await (await resolved).json();
  expect(resolution.outcome).toMatch(/Divine Smite \(free\).*deals .*deals /);
  await expect(prompt).toHaveCount(0);
});
