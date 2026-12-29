import { expect, test } from "@playwright/test";

test("shared rest count, optional DM target and sheet-only balances", async ({ page, context, request }) => {
  const player = await context.newPage();
  const base = "/api/rooms/charges";
  await page.goto("/charges/player=dm/sheet");
  await player.goto("/charges/player=player-1/sheet");
  const count = player.locator(".rest-dots i[data-filled=true]");
  await expect(player.locator(".rest-dots")).toHaveCount(0);
  await expect(player.getByRole("img", { name: /Short Rests .*0 taken/ })).toBeVisible();
  await expect(player.getByRole("button", { name: "Short Rest" })).toHaveCount(0);
  await page.getByRole("button", { name: "Settings" }).click();
  await page.locator("summary").filter({ hasText: "Short Rests" }).click();
  const input = page.getByLabel("Target per Long Rest");
  const save = page.getByRole("button", { name: "Save target" });
  await input.fill("100");
  await expect(save).toBeDisabled();
  await expect(page.getByText("Choose at most 8 Short Rests.")).toBeVisible();
  await input.fill("8");
  await save.click();
  await expect(count).toHaveCount(8);
  await input.fill("2");
  await save.click();
  await expect(count).toHaveCount(2);
  const short = page.getByRole("button", { name: "Short Rest", exact: true });
  await expect(short).toHaveText("");
  await expect(short.locator("svg")).toBeVisible();
  await expect(short).toHaveAttribute("title", /2 of 2 left/);
  await page.getByRole("button", { name: "Close settings" }).click();
  for (const [name, expected] of [["Short Rest", 1], ["Short Rest", 0], ["Long Rest", 2]] as const) {
    await page.getByRole("button", { name, exact: true }).click();
    await page.getByRole("button", { name: "Complete Rest" }).click();
    await expect(count).toHaveCount(expected);
    await expect(short.locator("i[data-filled=false]")).toHaveCount(2 - expected);
    await expect(short).toBeEnabled();
  }
  await player.reload();
  await expect(count).toHaveCount(2);
  await expect(player.locator(".sheet-charges")).toHaveCount(0);
  const start = await request.post(base + "/encounter?playerKey=dm", {
    data: [{ participantId: "player-1", initiative: 18 }, { participantId: "player-2", initiative: 12 }]
  });
  expect(start.ok()).toBeTruthy();
  await player.getByRole("button", { name: "Open Rose" }).click();
  const charges = player.getByRole("region", { name: "Remaining uses" });
  await expect(charges).toContainText("Level 1 4/4");
  await expect(charges).toContainText("Bonus Action 1/1");
  await expect(charges).toContainText("Reaction 1/1");
  const action = charges.locator(".charge").filter({ hasText: /^Action / });
  await expect(action).toHaveText("Action 1/1");
  const turnId = (await start.json()).encounter.turnId;
  expect((await request.post(base + "/sheet/player-1/dodge?playerKey=player-1&turnId=" + turnId)).ok()).toBeTruthy();
  await expect(action).toHaveText("Action 0/1");
  await page.getByRole("button", { name: "Open Guard" }).click();
  const dm = page.locator(".sheet-charges");
  await expect(dm).toContainText("Second Wind 2/2");
  // The open sheet must update over the socket even without periodic GET requests.
  await page.route("**/api/rooms/charges/sheet?*", route => route.abort());
  expect((await request.post(base + "/sheet/player-2/resources/secondWind?playerKey=dm&currentUses=0")).ok()).toBeTruthy();
  await expect(dm).toContainText("Second Wind 0/2");
});
