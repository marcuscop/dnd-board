import { expect, test } from "@playwright/test";

test("Quickening a cantrip blocks a free level 1 spell and leaves an ordinary Action", async ({ page, request }) => {
  const start = await request.post("/api/rooms/quicken/encounter?playerKey=dm", {
    data: [{ participantId: "player-1", initiative: 16 }]
  });
  expect(start.ok()).toBeTruthy();
  // Hold the initial encounter state until the HTTP sheet is visible.
  let releaseRoom!: () => void;
  const ready = new Promise<void>(resolve => { releaseRoom = resolve; });
  await page.routeWebSocket("**/ws", socket => {
    const server = socket.connectToServer();
    server.onMessage(async message => {
      await ready;
      socket.send(message);
    });
  });
  await page.goto("/quicken/player=player-1/sheet");
  const open = page.getByRole("button", { name: "Open Mara" });
  await open.click();
  const row = (text: string) => page.locator(".spell-row").filter({ hasText: text });
  const quicken = row("Wizard · Cantrip").getByRole("checkbox", { name: /Quickened Spell/ });
  await expect(quicken).toBeDisabled();
  releaseRoom();
  await expect(page.locator(".encounter-turn-notice")).toContainText("Current turn");
  await quicken.check();
  const response = page.waitForResponse(r => r.url().includes("/spells/quickened-") && r.request().method() === "POST");
  await row("Wizard · Cantrip").getByRole("button", { name: "Cast", exact: true }).click();
  const result = await response;
  expect(result.ok(), await result.text()).toBeTruthy();
  await expect(page.locator(".encounter-turn-notice")).toContainText("Quickened Spell used");
  await page.reload();
  await open.click();
  await expect(quicken).toBeDisabled();
  await expect(row("Burning Hands").getByRole("button", { name: "Damage", exact: true })).toBeDisabled();
  const normal = page.waitForResponse(r => r.url().includes("/spells/fireBolt-") && r.request().method() === "POST");
  await row("Sorcerer · Cantrip").getByRole("button", { name: "Cast", exact: true }).click();
  expect((await normal).ok()).toBeTruthy();
});
