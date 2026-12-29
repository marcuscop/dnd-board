import { expect, test } from "@playwright/test";

test("check the climb separately and choose which speed pays for travel", async ({ page, request }) => {
  const base = "/api/rooms/climb";
  expect((await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  })).ok()).toBeTruthy();
  await page.goto("/climb/player=player-1/sheet");
  const dialog = page.getByRole("dialog", { name: "Quick action for Rose" });
  async function pick() {
    await page.getByLabel("Search actions for Rose").fill("Climb");
    await dialog.getByRole("option", { name: /^Climb/ }).click();
  }
  await page.getByLabel("Search actions for Rose").fill("terr");
  for (const step of ["Move", "Climb", "Swim", "Crawl"]) {
    await expect(dialog.getByRole("option", { name: new RegExp("^" + step + "\\b") })).toBeVisible();
  }
  await dialog.getByRole("option", { name: /^Climb/ }).click();
  await expect(dialog).toContainText("Cost 10 ft");
  await dialog.getByLabel("Travel speed").selectOption("climb");
  await expect(dialog).toContainText("Cost 5 ft");
  const answer = page.waitForResponse(r => r.url().includes("/travel?"));
  await dialog.getByRole("button", { name: /Roll Athletics/ }).click();
  const { roll } = await (await answer).json();
  expect(roll.testDifficultyClass).toBe(15);
  await expect(dialog).toHaveCount(0);
  await pick();
  await expect(dialog).toContainText("0 ft spent · 40 ft left");
  await dialog.getByLabel("Difficult Terrain applies").check();
  await expect(dialog).toContainText("Cost 15 ft");
  await dialog.getByLabel("Travel speed").selectOption("climb");
  await expect(dialog).toContainText("Cost 10 ft");
  await dialog.getByRole("button", { name: "Climb", exact: true }).click();
  await expect(dialog).toHaveCount(0);
  await page.reload();
  await page.getByRole("button", { name: "Open Rose" }).click();
  const movement = page.getByRole("region", { name: "Movement", exact: true });
  await movement.getByLabel("Movement choice").selectOption("swim");
  await expect(movement).toContainText("10 ft spent · 30 ft left");
  await expect(movement).toContainText("rough water");
  await movement.getByLabel("Difficult Terrain applies").check();
  await movement.getByLabel("Dragging surcharge applies").check();
  await expect(movement).toContainText("Up to 7 ft on this route");
  await expect(movement).toContainText("5 ft distance + 5 ft swim + 5 ft terrain + 5 ft dragging");
  await expect(movement).toContainText("Cost 20 ft · 10 ft left after travel");
  await movement.getByLabel("Travel speed").selectOption("swim");
  await expect(movement).toContainText("Up to 10 ft on this route");
  await expect(movement).toContainText("5 ft distance + 5 ft terrain + 5 ft dragging");
  await expect(movement).toContainText("Cost 15 ft · 15 ft left after travel");
  await movement.getByLabel("Difficult Terrain applies").uncheck();
  await movement.getByLabel("Dragging surcharge applies").uncheck();
  await movement.getByLabel("Distance in feet").fill("31");
  await expect(movement.getByRole("button", { name: "Swim", exact: true })).toBeDisabled();
  await movement.getByLabel("Distance in feet").fill("30");
  await movement.getByRole("button", { name: "Swim", exact: true }).click();
  await expect(movement).toContainText("40 ft spent · 0 ft left");
});

test("losing a selected Climb Speed restores ordinary Speed without reopening the sheet", async ({ page, request }) => {
  const base = "/api/rooms/thief-climb";
  expect((await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  })).ok()).toBeTruthy();
  await page.goto("/thief-climb/player=player-1/sheet");
  await page.getByRole("button", { name: "Open Rose" }).click();
  const movement = page.getByRole("region", { name: "Movement", exact: true });
  await movement.getByLabel("Movement choice").selectOption("climb");
  await movement.getByLabel("Travel speed").selectOption("climb");
  await expect(movement).toContainText("Cost 5 ft");
  // Require the live update even if the periodic sheet fetch is unavailable.
  await expect(page.getByText(/^connected · You are Rose/)).toBeVisible();
  await page.route("**/api/rooms/thief-climb/sheet?*", route => route.abort());
  expect((await request.post(base + "/sheet/player-1/level?playerKey=dm&delta=-1&className=rogue")).ok()).toBeTruthy();
  await expect(movement.getByLabel("Travel speed")).toHaveCount(0);
  await page.unroute("**/api/rooms/thief-climb/sheet?*");
  await expect(movement).toContainText("Cost 10 ft");
  await movement.getByRole("button", { name: "Climb", exact: true }).click();
  await expect(movement).toContainText("10 ft spent · 20 ft left");
});
