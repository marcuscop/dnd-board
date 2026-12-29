import { expect, test } from "@playwright/test";

test("a selected defender can answer Shield while browsing quick actions and dismiss it on the sheet", async ({ browser, page, request }) => {
  const base = "/api/rooms/shield";
  const started = await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  });
  expect(started.ok()).toBeTruthy();
  let turnId = (await started.json()).encounter.turnId;
  const defender = await browser.newPage();
  await defender.goto("/shield/player=player-2/sheet");
  await defender.getByRole("searchbox", { name: "Search actions for Guard" }).click();
  const manual = defender.getByRole("dialog", { name: "Quick action for Guard" });
  await manual.getByRole("combobox").fill("Shield");
  await manual.getByRole("combobox").press("Enter");
  await expect(manual).toContainText("Interruptions");
  await expect(manual.getByLabel("Find a target")).toHaveCount(0);

  await page.goto("/shield/player=player-1/sheet");
  const dialog = page.getByRole("dialog", { name: "Quick action for Rose" });
  for (let round = 1; round <= 6; round++) {
    await expect(page.locator(".encounter-bar")).toContainText("Round " + round);
    await page.getByRole("searchbox", { name: "Search actions for Rose" }).click();
    await dialog.getByRole("combobox").fill("Blade");
    await dialog.getByRole("combobox").press("Enter");
    await dialog.getByRole("button", { name: "Guard" }).click();
    await dialog.getByRole("button", { name: "Confirm action" }).click();
    await expect(dialog).not.toBeVisible();
    const state = await (await request.get(base + "/sheet?playerKey=player-2")).json();
    if (state.pendingResolutionPrompts.length) break;
    // The fixture's attack misses only on a natural 1.
    for (let i = 0; i < 2; i++) {
      const advanced = await request.post(base + "/encounter/advance", { params: { playerKey: "dm", turnId } });
      expect(advanced.ok()).toBeTruthy();
      turnId = (await advanced.json()).encounter.turnId;
    }
  }
  await expect(manual).not.toBeVisible();
  await expect(page.locator(".resolution-prompt-card")).toHaveCount(0);
  const prompt = defender.locator(".resolution-prompt-card");
  await expect(prompt).toContainText("Shield");
  await prompt.getByRole("button", { name: "Level 1 slot" }).click();
  await expect(prompt).toHaveCount(0);
  await expect(defender.locator(".condition-pill", { hasText: "Shielded" })).toBeVisible();
  await defender.getByRole("button", { name: "Open Guard" }).click();
  const status = defender.locator(".encounter-turn-notice");
  await expect(status).toContainText("Shielded until the start of Guard’s next turn");
  await status.getByRole("button", { name: "Dismiss Shield" }).click();
  await expect(status).not.toContainText("Shielded");
  await expect(status).toContainText("Reactions 0/1");
  await defender.close();
});
