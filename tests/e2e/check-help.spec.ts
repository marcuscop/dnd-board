import { expect, test } from "@playwright/test";

test("choose an ally and tool inline, review Help, and rule on proximity before the check", async ({ page, request, browser }) => {
  const base = "/api/rooms/help-check";
  expect((await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  })).ok()).toBeTruthy();
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=adjudication")).ok()).toBeTruthy();
  await page.goto("/help-check/player=dm/sheet");
  const player = await browser.newPage();
  await player.goto("/help-check/player=player-1/sheet");
  const name = "Quick action for Scout";
  await player.getByRole("searchbox", { name: "Search actions for Scout" }).click();
  const dialog = player.getByRole("dialog", { name });
  await dialog.getByLabel("Find an action").fill("Help with a check");
  await expect(dialog.getByRole("option", { name: /Help with a check/ })).toHaveAttribute("aria-selected", "true");
  await dialog.getByLabel("Find an action").press("Enter");
  await expect(dialog.getByRole("heading", { name: "Help with a check" })).toBeVisible();
  await player.locator('[data-roll-drop-sheet-id="player-2"] .sheet-portrait').click();
  await expect(dialog.getByRole("combobox", { name: "Ally", exact: true })).toHaveValue("player-2");
  await dialog.getByRole("combobox", { name: "Proficiency", exact: true }).selectOption("tool/thievesTools");
  await dialog.getByLabel(/near enough/).check();
  await dialog.getByRole("button", { name: "Send to DM" }).click();
  const proposal = page.getByRole("article", { name: "Pending action" });
  await expect(proposal).toContainText("Marina");
  await expect(proposal).toContainText(/Thieves.*Tools/);
  await proposal.getByRole("button", { name: "Approve" }).click();
  await expect(proposal).toHaveCount(0);
  await page.getByRole("button", { name: "Open Marina" }).click();
  const assistance = page.getByRole("region", { name: "Check assistance" });
  await expect(assistance).toContainText("Scout helps Marina");
  await assistance.getByRole("button", { name: "Rule assistance impossible" }).click();
  await expect(assistance).not.toContainText("Scout helps Marina");
  await player.close();
});
