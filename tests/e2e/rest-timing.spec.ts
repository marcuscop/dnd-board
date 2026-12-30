import { expect, test } from "@playwright/test";

test("record interruptions, resume after reload and complete only for participants", async ({ page, context, request }) => {
  const player = await context.newPage();
  for (const id of ["player-1", "player-2"]) {
    expect((await request.post("/api/rooms/rest-timing/sheet/" + id + "/hp?playerKey=dm", {data:{current:5}})).ok()).toBeTruthy();
  }
  await page.goto("/rest-timing/player=dm/sheet");
  await player.goto("/rest-timing/player=player-1/sheet");
  const button = page.getByRole("button", { name: "Long Rest", exact: true });
  const dialog = page.getByRole("dialog", { name: "Long Rest" });
  await button.click();
  await dialog.getByLabel("Guard").uncheck();
  await dialog.getByLabel("Outcome").selectOption("initiative");
  await dialog.getByLabel(/Minutes rested/).fill("59");
  await expect(dialog).toContainText("No recovery");
  await dialog.getByLabel(/Minutes rested/).fill("90");
  await dialog.getByLabel(/Resume immediately/).check();
  await expect(dialog).toContainText("Short Rest benefits apply");
  await dialog.getByRole("button", { name: "Record interruption" }).click();
  await expect(player.locator(".rest-progress")).toContainText("7 h 30 min left");
  await expect(player.getByRole("img", { name: /Short Rests .*1 taken/ })).toBeVisible();
  await page.reload();
  await expect(page.getByRole("button", { name: "Short Rest", exact: true })).toBeDisabled();
  await button.click();
  await expect(dialog).not.toContainText("Guard");
  await dialog.getByLabel("Outcome").selectOption("damage");
  await dialog.getByLabel(/Minutes rested/).fill("30");
  await dialog.getByLabel(/Resume immediately/).check();
  await dialog.getByRole("button", { name: "Record interruption" }).click();
  await expect(player.locator(".rest-progress")).toContainText("8 h left");
  await expect(player.getByRole("img", { name: /Short Rests .*1 taken/ })).toBeVisible();
  await button.click();
  await dialog.getByRole("button", { name: "Complete Rest" }).click();
  await expect(player.locator(".rest-progress")).toHaveCount(0);
  await expect(player.locator('[data-roll-drop-sheet-id="player-1"]')).toContainText("HP 40/40");
  await expect(player.locator('[data-roll-drop-sheet-id="player-2"]')).toContainText("HP 5/100");
});
