import { expect, test } from "@playwright/test";

test("a Fighter can see an unused extra action until it pays for an attack", async ({ request, page }) => {
  const start = await request.post("/api/rooms/surge/encounter?playerKey=dm", {
    data: [{ participantId: "player-1", initiative: 16 }]
  });
  expect(start.ok()).toBeTruthy();
  await page.goto("/surge/player=player-1/sheet");
  await page.getByRole("button", { name: "Open Scout" }).click();
  // The HTTP sheet can render before the socket supplies the turn ID.
  const bar = page.locator(".encounter-turn-notice");
  await expect(bar).toContainText("Current turn · Action 1/1");
  const surge = page.locator(".resource-row", { hasText: "Action Surge" });
  const activation = page.waitForResponse(r => r.url().includes("/rolls/actionSurge") && r.request().method() === "POST");
  await surge.getByRole("button", { name: "Roll", exact: true }).click();
  expect((await activation).ok()).toBeTruthy();
  await expect(bar).toContainText("Action Surge · +1 action");
  await page.reload();
  await page.getByRole("button", { name: "Open Scout" }).click();
  await expect(bar).toContainText("Action Surge · +1 action");
  const attack = page.locator(".attack-actions").filter({ hasText: "Unarmed Strike" });
  await attack.getByRole("button", { name: "Attack", exact: true }).click();
  await expect(bar).not.toContainText("Action Surge");
  await expect(bar).toContainText("Current turn · Action 1/1");
});
