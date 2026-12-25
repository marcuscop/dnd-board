import { expect, test } from "@playwright/test";

test("create a slot and convert it after a sheet reload", async ({ page }) => {
  const open = async () => {
    await page.goto("/font/player=player-1/sheet");
    await page.getByRole("button", { name: "Open Mara" }).click();
  };
  await open();
  const exchange = page.getByRole("group", { name: "Exchange resources" });
  await expect(exchange).toContainText("Bonus Action");
  await exchange.getByRole("button").click();
  await expect(exchange.getByRole("status")).toContainText("Sorcery Points −2");
  await open();
  await expect(exchange).toContainText("No action required");
  await exchange.getByRole("button").click();
  await expect(exchange.getByRole("status")).toContainText("Sorcery Points +1");
});
