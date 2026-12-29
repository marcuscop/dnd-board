import { expect, test } from "@playwright/test";

test("DM records natural sleep and waking leaves the player Prone", async ({ page, context }) => {
  const player = await context.newPage();
  await player.goto("/natural-sleep/player=player-1/sheet");
  await page.goto("/natural-sleep/player=dm/sheet");
  await page.getByRole("button", { name: "Open Rose" }).click();
  const sleep = page.getByRole("checkbox", { name: "Natural sleep" });
  await sleep.click();
  const card = player.locator('[data-roll-drop-sheet-id="player-1"]');
  await expect(card).toContainText("Natural sleep");
  await expect(card).toContainText("Prone");
  await expect(card).toContainText("Unconscious");
  await player.getByRole("button", { name: "Open Rose" }).click();
  await expect(player.getByRole("button", { name: "Unconscious", exact: true })).toBeDisabled();
  await expect(player.getByRole("checkbox", { name: "Natural sleep" })).toHaveCount(0);
  await player.getByRole("button", { name: "Back to sheets" }).click();
  await page.reload();
  await page.getByRole("button", { name: "Open Rose" }).click();
  await expect(sleep).toBeChecked();
  await sleep.click();
  await expect(card).not.toContainText("Natural sleep");
  await expect(card).not.toContainText("Unconscious");
  await expect(card).toContainText("Prone");
});
