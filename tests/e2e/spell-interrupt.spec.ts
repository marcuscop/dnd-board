import { expect, test } from "@playwright/test";

test("a responder can interrupt a free cast before targeting", async ({ page, request }) => {
  const base = "/api/rooms/interrupt";
  const cast = await request.post(base + "/sheet/player-1/spells/burningHands/rolls/damage?playerKey=player-1");
  expect(await cast.json()).toMatchObject({ awaitingReaction: true });
  await page.goto("/interrupt/player=player-2/sheet");
  const prompt = page.locator(".resolution-prompt-card");
  await expect(prompt).toContainText("60 feet");
  const board = await page.context().newPage();
  const sheets = "**/rooms/interrupt/sheet?*";
  const initial = board.waitForResponse(sheets);
  await board.goto("/interrupt/player=player-2");
  await (await initial).finished();
  const held = board.locator(".roll-decision:modal");
  // A slow reconciliation must not hide a failed response. Keep retries locked until it finishes.
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  await board.route(sheets, async route => { await gate; await route.continue(); }, { times: 1 });
  await board.route("**/respond?*", route => route.fulfill({ status: 503 }), { times: 1 });
  const rejected = board.waitForResponse("**/respond?*");
  const refresh = board.waitForRequest(sheets);
  await held.getByRole("button", { name: /Counterspell · Level 3 · DC 15/ }).click();
  try {
    expect((await rejected).status()).toBe(503);
    await refresh;
    await expect(held.getByRole("alert")).toContainText("try again");
    await expect(held.getByRole("button", { name: /Counterspell · Level 3/ })).toBeDisabled();
  } finally {
    release();
  }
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
  await page.clock.install();
  const sheets = "**/rooms/defend/sheet?*";
  const initial = page.waitForResponse(sheets);
  await page.goto("/defend/player=dm/sheet");
  await (await initial).finished();
  const prompt = page.locator(".resolution-prompt-card");
  await expect(prompt).toContainText("Mara is casting a spell");
  // A poll started before a reply cannot reconcile the reply, even if it finishes later.
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  let first = true;
  await page.route(sheets, async route => {
    if (!first) return route.continue();
    first = false;
    await gate;
    await route.continue();
  });
  const polling = page.waitForRequest(sheets);
  await page.clock.fastForward(10001);
  await polling;
  await page.route("**/respond?*", route => route.fulfill({ status: 503 }), { times: 1 });
  const fresh = page.waitForResponse(sheets);
  try {
    await prompt.getByRole("button", { name: /Counterspell · Level 3 · DC 15/ }).click();
    await expect(prompt.getByRole("alert")).toContainText("try again");
    expect((await fresh).ok()).toBeTruthy();
  } finally {
    release();
  }
  await page.unrouteAll({behavior: "wait"});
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
