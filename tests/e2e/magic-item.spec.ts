import { expect, test } from "@playwright/test";

test("the DM grants a chime and the player spends a charge to cast Knock", async ({ page, request }) => {
  await page.goto("/chime/player=dm/sheet");
  await page.getByRole("button", { name: "Open Scout" }).click();
  await page.getByText("DM · Grant equipment").click();
  await page.getByLabel("Equipment to grant").selectOption("chimeOfOpening");
  await page.getByRole("button", { name: "Grant item" }).click();
  await expect(page.locator(".inventory strong")).toContainText("10 uses");

  const start = await request.post("/api/rooms/chime/encounter?playerKey=dm", {
    data: [{ participantId: "player-1", initiative: 16 }]
  });
  expect(start.ok()).toBeTruthy();
  await page.goto("/chime/player=player-1/sheet");
  await page.getByRole("button", { name: "Open Scout" }).click();
  await expect(page.locator(".encounter-turn-notice")).toContainText("Current turn · Action 1/1");
  const bag = page.locator(".inventory");
  await expect(bag).toContainText("Arcane Lock for 10 minutes");
  await bag.getByLabel("Visible object within 60 feet").fill("Vault door");
  await bag.getByRole("button", { name: "Cast Knock (Magic action)" }).click();
  await expect(bag.locator("output")).toContainText("Knock on Vault door");
  await expect(bag.locator("strong")).toContainText("9 uses");
  await expect(page.locator(".encounter-turn-notice")).toContainText("Action 0/1");
});
