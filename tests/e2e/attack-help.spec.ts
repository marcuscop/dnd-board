import { expect, test } from "@playwright/test";

test("distract an enemy inline and let the DM review and correct alliances", async ({ page, request, browser }) => {
  const base = "/api/rooms/help-attack";
  expect((await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2, 3].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  })).ok()).toBeTruthy();
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=adjudication")).ok()).toBeTruthy();
  await page.goto("/help-attack/player=dm/sheet");
  const player = await browser.newPage();
  await player.goto("/help-attack/player=player-1/sheet");
  const name = "Quick action for Scout";
  await player.getByRole("searchbox", { name: "Search actions for Scout" }).click();
  const dialog = player.getByRole("dialog", { name });
  await dialog.getByLabel("Find an action").fill("distract");
  await expect(dialog.getByRole("option", { name: /Help with an attack/ })).toHaveAttribute("aria-selected", "true");
  await dialog.getByLabel("Find an action").press("Enter");
  await expect(dialog.getByRole("heading", { name: "Help with an attack" })).toBeVisible();
  await player.locator('[data-roll-drop-sheet-id="player-3"] .sheet-portrait').click();
  await expect(dialog.getByRole("combobox", { name: "Enemy" })).toHaveValue("player-3");
  await expect(dialog.getByRole("checkbox", { name: "Guard" })).toHaveCount(0);
  await dialog.getByRole("checkbox", { name: "Marina" }).check();
  await dialog.getByLabel(/within 5 feet/).check();
  await dialog.getByRole("button", { name: "Send to DM" }).click();
  const proposal = page.getByRole("article", { name: "Pending action" });
  await expect(proposal).toContainText("Distract Guard within 5 feet");
  await expect(proposal).toContainText("Marina");
  await proposal.getByRole("button", { name: "Approve" }).click();
  await expect(proposal).toHaveCount(0);
  await page.getByRole("button", { name: "Open Guard" }).click();
  const help = page.getByRole("region", { name: "Attack assistance" });
  await expect(help).toContainText("Scout distracts Guard");
  await help.getByText("Correct allies").click();
  await help.getByRole("checkbox", { name: "Marina" }).uncheck();
  await help.getByRole("button", { name: "Update allies" }).click();
  await expect(help).toContainText("Allies · none");
  await player.close();
});
