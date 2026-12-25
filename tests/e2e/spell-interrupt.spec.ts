import { expect, test } from "@playwright/test";

test("a responder can interrupt a free cast before targeting", async ({ page, request }) => {
  const base = "/api/rooms/interrupt";
  const cast = await request.post(base + "/sheet/player-1/spells/burningHands/rolls/damage?playerKey=player-1");
  expect(await cast.json()).toMatchObject({ awaitingReaction: true });
  await page.goto("/interrupt/player=player-2/sheet");
  const prompt = page.locator(".resolution-prompt-card");
  await expect(prompt).toContainText("60 feet");
  const board = await page.context().newPage();
  await board.goto("/interrupt/player=player-2");
  const held = board.locator(".roll-decision:modal");
  await board.route("**/respond?*", route => route.fulfill({ status: 503 }), { times: 1 });
  await held.getByRole("button", { name: /Counterspell · Level 3 · DC 15/ }).click();
  await expect(held.getByRole("alert")).toContainText("try again");
  const response = board.waitForResponse(r => r.url().includes("/respond?"));
  await held.getByRole("button", { name: /Counterspell · Level 3 · DC 15/ }).click();
  await expect(held).toHaveCount(0);
  expect((await response).ok()).toBeTruthy();
  await expect(prompt).toHaveCount(0);
  const data = await (await request.get(base + "/sheet/player-2?playerKey=dm")).json();
  expect(data.sheet.resources).toContainEqual(expect.objectContaining({ spellSlotLevel: 3, currentUses: 1 }));
});

test("a DM can follow the response back to the original caster", async ({ page, request }) => {
  const base = "/api/rooms/defend";
  const cast = await request.post(base + "/sheet/player-1/spells/burningHands/rolls/damage?playerKey=player-1");
  expect(await cast.json()).toMatchObject({ awaitingReaction: true });
  await page.goto("/defend/player=dm/sheet");
  const prompt = page.locator(".resolution-prompt-card");
  for (const caster of ["Mara", "Ward"]) {
    await expect(prompt).toContainText(caster + " is casting a spell");
    const response = page.waitForResponse(r => r.url().includes("/respond?"));
    await prompt.getByRole("button", { name: /Counterspell · Level 3 · DC 15/ }).click();
    expect((await response).ok()).toBeTruthy();
  }
  await expect(prompt).toHaveCount(0);
  const data = await (await request.get(base + "/sheet/player-1?playerKey=dm")).json();
  expect(data.sheet.resources).toContainEqual(expect.objectContaining({ spellSlotLevel: 3, currentUses: 1 }));
});
