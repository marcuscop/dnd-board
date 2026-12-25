import { expect, test } from "@playwright/test";

test("place without attacking, then select a card from the force's new position after reload", async ({ page, request }) => {
  const base = "/api/rooms/repeat-weapon";
  const order = [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }));
  const start = await request.post(base + "/encounter?playerKey=dm", { data: order });
  let encounter = (await start.json()).encounter;
  let releaseRoom!: () => void;
  const ready = new Promise<void>(resolve => { releaseRoom = resolve; });
  await page.routeWebSocket("**/ws", socket => {
    const server = socket.connectToServer();
    server.onMessage(async message => {
      await ready;
      socket.send(message);
    });
  });
  await page.goto("/repeat-weapon/player=player-1/sheet");
  const dialog = page.getByRole("dialog", { name: "Quick action for Rose" });
  async function pick(name: string) {
    await page.getByLabel("Search actions for Rose").fill(name);
    await dialog.getByRole("option", { name: new RegExp(name) }).click();
  }
  await pick("Place Spiritual Weapon");
  await expect(dialog).toContainText("60 feet");
  const cost = dialog.getByLabel("Casting cost");
  await expect(cost).toBeDisabled();
  releaseRoom();
  await cost.selectOption("3");
  await dialog.getByLabel(/confirm placement/).check();
  await dialog.getByRole("button", { name: "Place Spiritual Weapon" }).click();
  await expect(dialog).toHaveCount(0);
  await expect(page.locator(".concentration-pill")).toContainText("Spiritual Weapon");
  await expect(page.locator(".roll-card")).toHaveCount(0);
  await pick("Repeat Spiritual Weapon");
  await expect(dialog).toContainText("later turn");
  await expect(dialog.getByRole("button", { name: "Repeat attack" })).toHaveCount(0);
  for (let i = 0; i < 2; i++) {
    const response = await request.post(base + "/encounter/advance", { params: { playerKey: "dm", turnId: encounter.turnId } });
    encounter = (await response.json()).encounter;
  }
  await page.reload();
  await expect(page.getByText("Round 2", { exact: true })).toBeVisible();
  await pick("Repeat Spiritual Weapon");
  await expect(dialog).toContainText("Level 3 · 9 caster turns left");
  await expect(dialog.getByLabel("Casting cost")).toHaveCount(0);
  await page.getByRole("button", { name: "Target Guard" }).click();
  const strike = dialog.getByRole("button", { name: "Repeat attack" });
  await expect(strike).toBeDisabled();
  await dialog.getByLabel(/within 5 feet of the force/).check();
  const sent = page.waitForResponse(r => r.url().includes("/repeat/strike"));
  await strike.click();
  const response = await sent;
  expect(response.ok(), await response.text()).toBeTruthy();
  expect(new URL(response.url()).searchParams.get("targets")).toBe('["player-2"]');
  await expect(dialog).toHaveCount(0);
  await expect(page.locator(".roll-card").first()).toContainText("Guard");
  await page.getByRole("button", { name: "Open Rose" }).click();
  await page.getByRole("button", { name: "End Concentration", exact: true }).click();
  await expect(page.getByText(/9 caster turns left/)).toHaveCount(0);
});
