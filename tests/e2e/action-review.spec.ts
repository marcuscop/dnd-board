import { expect, test } from "@playwright/test";

test("DM can review a player's declaration before payment and add a recipient", async ({ browser, page }) => {
  await page.goto("/review/player=dm/sheet");
  await page.getByText(/^Action settings/).click();
  await page.getByLabel("Player action review").selectOption("approval");
  await expect(page.getByLabel("Player action review")).toHaveValue("approval");
  const player = await browser.newPage();
  await player.goto("/review/player=player-1/sheet");
  await player.getByRole("button", { name: "Quick action for Merlin" }).click();
  const dialog = player.getByRole("dialog", { name: "Quick action for Merlin" });
  await dialog.getByRole("combobox").fill("fireball");
  await dialog.getByRole("combobox").press("Enter");
  await dialog.getByRole("button", { name: /Grunt 1/ }).click();
  await dialog.getByLabel("Intent (optional)").fill("Behind the cart");
  await dialog.getByRole("button", { name: "Send to DM" }).click();
  await expect(player.getByRole("button", { name: "Withdraw" })).toBeVisible();
  const action = page.getByRole("article", { name: "Pending action" });
  await expect(action).toContainText("Behind the cart");
  await expect(action).toContainText("Grunt 1");
  await action.getByRole("button", { name: /Grunt 2/ }).click();
  await action.getByRole("button", { name: "Approve" }).click();
  await expect(action).toHaveCount(0);
  await expect(player.getByRole("button", { name: "Withdraw" })).toHaveCount(0);
  await expect(player.getByText(/Last review · Approved/)).toBeVisible();
  const state = await (await page.request.get("/api/rooms/review/sheet?playerKey=dm")).json();
  for (const sheet of state.sheets.slice(1)) expect(sheet.hp.current).toBeLessThan(100);
  await player.close();
});
