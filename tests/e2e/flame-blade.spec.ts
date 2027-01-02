import { expect, test } from "@playwright/test";

test("evoke on Self and choose a melee target only for the Magic action", async ({ page, request }) => {
  const base = "/api/rooms/flame-blade";
  const started = await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  });
  expect(started.ok()).toBeTruthy();
  await page.goto("/flame-blade/player=player-1/sheet");
  const name = "Quick action for Rose";
  const dialog = page.getByRole("dialog", { name });
  async function select() {
    await expect(page.getByText("Round 1", { exact: true })).toBeVisible();
    await page.getByRole("searchbox", { name: "Search actions for Rose" }).click();
    await dialog.getByLabel("Find an action").fill("Flame Blade");
    await dialog.getByRole("option", { name: /Flame Blade/ }).click();
  }
  await select();
  await expect(dialog.getByLabel("Find a target")).toHaveCount(0);
  await dialog.getByLabel("Casting cost").selectOption("3");
  await dialog.getByLabel(/confirm the components/).check();
  await dialog.getByRole("button", { name: /Evoke · Bonus Action/ }).click();
  await expect(dialog).not.toBeVisible();
  // Simulate an edited preparation on reload, while the casting is still live.
  let edited = true;
  function removePreparation(state: { sheets: { id: string; spells: unknown[] }[] }) {
    state.sheets.find(s => s.id === "player-1")!.spells = [];
  }
  await page.routeWebSocket("**/ws", socket => {
    const server = socket.connectToServer();
    server.onMessage(message => {
      if (edited && typeof message === "string") {
        const state = JSON.parse(message);
        if (state.type === "sheet_state") {
          removePreparation(state);
          socket.send(JSON.stringify(state));
          return;
        }
      }
      socket.send(message);
    });
  });
  const sheetUrl = "**/api/rooms/flame-blade/sheet?playerKey=*";
  await page.route(sheetUrl, async route => {
    const response = await route.fetch();
    const json = await response.json();
    removePreparation(json);
    await route.fulfill({ response, json });
  });
  await page.reload();
  await select();
  await expect(dialog.getByRole("button", { name: "End Concentration" })).toBeEnabled();
  await expect(dialog.getByRole("button", { name: "Let go" })).toBeEnabled();
  await expect(dialog.getByLabel("Find a target")).toHaveCount(0);
  // The socket can render the edited sheet before the HTTP intercept finishes.
  await page.unrouteAll({ behavior: "wait" });
  edited = false;
  // The existing blade requires no new Verbal component to strike.
  expect((await request.post(base + "/sheet/player-1/voice-blocked?playerKey=dm&active=true")).ok()).toBeTruthy();
  await page.reload();
  await select();
  await expect(dialog).toContainText("Level 3 · In hand");
  await expect(dialog).toContainText("Bright light");
  const strike = dialog.getByRole("button", { name: /Strike · Magic action/ });
  await expect(strike).toBeDisabled();
  await dialog.getByRole("button", { name: "Rose", exact: true }).click();
  await dialog.getByLabel(/Target within reach/).check();
  await dialog.getByRole("button", { name: "Guard", exact: true }).click();
  await expect(strike).toBeDisabled();
  await dialog.getByLabel(/Target within reach/).check();
  const sent = page.waitForResponse(r => r.url().includes("/conjured/strike"));
  await strike.click();
  const result = await sent;
  expect(result.ok(), await result.text()).toBeTruthy();
  expect(new URL(result.url()).searchParams.get("targets")).toBe('["player-2"]');
  await expect(dialog).not.toBeVisible();
  const attack = page.locator('[data-roll-drop-sheet-id="player-1"] .roll-card');
  await expect(attack.getByRole("img", { name: "Attack" })).toBeVisible();
  await expect(attack).not.toHaveClass(/draggable/);
  await expect(attack).toContainText("Guard");
  const state = await (await request.get(base + "/sheet?playerKey=player-1")).json();
  const resolution = state.rollHistory.findLast((entry: { resolution?: {targetSheetId:string} }) =>
    entry.resolution?.targetSheetId === "player-2").resolution;
  const { attackHit, criticalHit } = resolution.roll;
  expect(typeof attackHit).toBe("boolean");
  await expect(attack.getByText(attackHit ? criticalHit ? "Critical hit" : "Hit" : "Miss", { exact: true })).toBeVisible();
  await expect(attack.locator(".die-badge")).toHaveCount(attackHit ? 2 : 1);
  await expect(attack.getByRole("img", { name: "Damage" })).toHaveCount(attackHit ? 1 : 0);
  if (attackHit) {
    await expect(attack.locator(".attack-damage")).toContainText("Fire damage");
    await expect(attack.locator(".hp-lost")).toContainText(resolution.hitPointsLost + " HP lost");
  }
});
