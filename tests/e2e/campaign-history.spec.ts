import { expect, test } from "@playwright/test";

test("DM correction reaches another player and remains after reload", async ({ browser }, info) => {
  const room = "history-test-" + info.repeatEachIndex;
  const dm = await browser.newPage();
  const player = await browser.newPage();
  await dm.goto("/" + room + "/player=dm/sheet");
  await player.goto("/" + room + "/player=Marina/sheet");
  await dm.getByRole("button", { name: "Open Marina" }).click();
  await dm.getByRole("button", { name: "History & HP" }).click();
  const field = dm.getByRole("spinbutton", { name: /Marina/ });
  await field.fill("1");
  await dm.getByRole("button", { name: "Correct HP" }).click();
  await expect(dm.getByRole("dialog", { name: "Campaign history" })).toContainText("→ 1");
  await player.reload();
  await player.getByRole("button", { name: "Campaign history" }).click();
  await expect(player.getByRole("dialog", { name: "Campaign history" })).toContainText("Marina · HP");
  await expect(player.getByRole("button", { name: "Correct HP" })).toHaveCount(0);
  await player.close();
  await dm.close();
});

test("DM can confirm first aid and restore a stable character", async ({ page }) => {
  await page.goto("/first-aid/player=dm/sheet");
  await page.getByRole("button", { name: "Open Marina" }).click();
  const history = page.getByRole("button", { name: "History & HP" });
  await history.click();
  const hp = page.getByRole("spinbutton", { name: /Marina/ });
  await hp.fill("0");
  await page.getByRole("button", { name: "Correct HP" }).click();
  await page.getByRole("button", { name: "Stabilize" }).click();
  await expect(page.getByRole("dialog", { name: "Campaign history" })).toContainText("Stable ·");
  await page.reload();
  await page.getByRole("button", { name: "Open Marina" }).click();
  const row = page.locator(".saving-throw-row").filter({ hasText: "Death Save" });
  await expect(row).toContainText("Stable");
  await expect(row.getByRole("button", { name: "Roll Save" })).toBeDisabled();
  await history.click();
  await hp.fill("1");
  await page.getByRole("button", { name: "Correct HP" }).click();
  await expect(page.getByRole("dialog", { name: "Campaign history" })).toContainText("HP 0 → 1");
});
