import { expect, test } from "@playwright/test";

test("a responder can interrupt a free cast before targeting", async ({ page, request }) => {
  const base = "/api/rooms/interrupt";
  const cast = await request.post(base + "/sheet/player-1/spells/burningHands/rolls/damage?playerKey=player-1");
  expect(await cast.json()).toMatchObject({ awaitingReaction: true });
  await page.goto("/interrupt/player=player-2/sheet");
  const prompt = page.locator(".resolution-prompt-card");
  await expect(prompt).toContainText("60 feet");
  const response = page.waitForResponse(r => r.url().includes("/respond?"));
  await prompt.getByRole("button", { name: /Counterspell · Level 3 · DC 15/ }).click();
  expect((await response).ok()).toBeTruthy();
  await expect(prompt).toHaveCount(0);
  const data = await (await request.get(base + "/sheet/player-2?playerKey=dm")).json();
  expect(data.sheet.resources).toContainEqual(expect.objectContaining({ spellSlotLevel: 3, currentUses: 1 }));
});
