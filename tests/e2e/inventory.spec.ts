import { expect, test } from "@playwright/test";

test("DM opens the merchant and a player buys and consumes a ration", async ({ browser }) => {
  const dm = await browser.newPage();
  const player = await browser.newPage();
  for (const [page, key] of [[dm, "dm"], [player, "Marina"]] as const) {
    await page.goto("/merchant-test/player=" + key + "/sheet");
    await page.getByRole("button", { name: "Open Marina" }).click();
  }
  const shop = player.locator(".inventory");
  await expect(shop.getByText("Open merchant")).toHaveCount(0);
  await dm.getByLabel("Amount in CP").fill("100");
  await dm.getByText("Set purse (CP)").click();
  await expect(shop).toContainText("1 GP");
  await dm.getByText("Open merchant").click();
  await shop.getByLabel("Merchant stock").selectOption("rations");
  await shop.getByRole("button", { name: "Buy" }).click();
  await expect(shop).toContainText("5 SP");
  await player.reload();
  await player.getByRole("button", { name: "Open Marina" }).click();
  await shop.getByText("Eat one").click();
  await expect(shop).toContainText("consumed");
  await expect(dm.locator(".inventory").getByText("Eat one")).toHaveCount(0);
  await dm.close();
  await player.close();
});
