import { expect, test } from "@playwright/test";

test("mapless crossing and a separate involuntary shared-space ruling", async ({ page, request }) => {
  const base = "/api/rooms/occupied";
  expect((await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  })).ok()).toBeTruthy();
  await page.goto("/occupied/player=player-1/sheet");
  const shared = page.getByRole("button", { name: "Shared space ruling" });
  await expect(shared).toHaveCount(0);
  await page.getByLabel("Search actions for Rose").fill("occupied");
  const dialog = page.getByRole("dialog", { name: "Quick action for Rose" });
  await dialog.getByRole("option", { name: /^Move\b/ }).click();
  await dialog.getByLabel("Cross another creature").check();
  const mover = dialog.getByLabel("Mover size");
  await expect(mover.locator("option")).toHaveText(["Choose size", "tiny · 4 per square", "small · 1 square",
    "medium · 1 square", "large · 2×2 squares", "huge · 3×3 squares", "gargantuan · 4×4 squares"]);
  if (await mover.isEnabled()) await mover.selectOption("medium");
  await dialog.getByLabel("Occupant size").selectOption(await mover.inputValue());
  const move = dialog.getByRole("button", { name: "Move", exact: true });
  await expect(move).toBeDisabled();
  await dialog.getByLabel("Passage through").selectOption("ally");
  await expect(dialog).toContainText("Cost 5 ft");
  await dialog.getByLabel("Willingly stop").check();
  await expect(move).toBeDisabled();
  await dialog.getByLabel("Willingly stop").uncheck();
  await dialog.getByLabel("Passage through").selectOption("incapacitated");
  await expect(dialog.getByLabel("Difficult Terrain applies")).toBeChecked();
  await expect(dialog).toContainText("Cost 10 ft");
  const sent = page.waitForResponse(r => r.url().includes("/travel?"));
  await move.click();
  expect((await (await sent).json()).movementSpent).toBe(10);
  await page.goto("/occupied/player=dm/sheet");
  await shared.click();
  const ruling = page.getByRole("dialog", { name: "Shared space" });
  const size = ruling.getByLabel("Mover size");
  if (await size.isEnabled()) await size.selectOption("medium");
  await ruling.getByLabel("Occupant size").selectOption("tiny");
  await expect(ruling).toContainText("No new Prone");
  await ruling.getByLabel("Occupant size").selectOption("huge");
  await expect(ruling).toContainText("Falls Prone");
  await ruling.getByRole("button", { name: "Confirm and end turn" }).click();
  await expect(ruling).not.toBeVisible();
  await expect(page.locator(".encounter-queue .current")).not.toContainText("Rose");
  await page.reload();
  await expect(page.locator(".sheet-card").filter({ hasText: "Rose" }).first()).toContainText(/prone/i);
});
