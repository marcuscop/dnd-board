import { expect, test } from "@playwright/test";

test("quick movement onto ice waits for the owner and the DM can report displacement", async ({ page, request }) => {
  const base = "/api/rooms/ice";
  expect((await request.post(base + "/sheet/player-1/save-preference?playerKey=player-1&enabled=true")).ok()).toBeTruthy();
  expect((await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  })).ok()).toBeTruthy();
  await page.goto("/ice/player=player-1/sheet");
  const dialog = page.getByRole("dialog", { name: "Quick action for Rose" });
  await page.getByLabel("Search actions for Rose").fill("slippery ice");
  await dialog.getByRole("option", { name: /^Move/ }).click();
  await dialog.getByLabel("Slippery Ice").check();
  await expect(dialog.getByLabel("Difficult Terrain applies")).toBeDisabled();
  await expect(dialog).toContainText("Cost 10 ft");
  await dialog.getByRole("button", { name: "Move", exact: true }).click();
  await expect(page.getByRole("dialog").filter({ hasText: "Slippery Ice" })).toContainText("DC 10");
  await page.getByRole("button", { name: "Fail without rolling" }).click();
  await page.getByRole("button", { name: "Open Rose" }).click();
  await expect(page.getByText(/On Slippery Ice · DC 10/)).toBeVisible();
  const movement = page.getByRole("region", { name: "Movement", exact: true });
  await expect(movement).toContainText("10 ft spent");
  await movement.getByLabel("Movement choice").selectOption("crawl");
  await expect(movement.getByLabel("Slippery Ice")).toBeChecked();
  await expect(movement).toContainText("Cost 15 ft");
  await page.goto("/ice/player=dm/sheet");
  await page.getByRole("button", { name: "Open Rose" }).click();
  await page.getByText("Slippery Ice · on ice", {exact: true}).click();
  await page.getByRole("button", { name: "Leave ice" }).click();
  await expect(page.getByText("Slippery Ice · off ice", {exact: true})).toBeVisible();
});
