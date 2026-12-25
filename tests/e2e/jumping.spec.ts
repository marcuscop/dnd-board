import { expect, test } from "@playwright/test";

test("choose an approach, vault separately and resolve a difficult landing", async ({ page, request }) => {
  expect((await request.post("/api/rooms/jump/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  })).ok()).toBeTruthy();
  await page.goto("/jump/player=player-1/sheet");
  const dialog = page.getByRole("dialog", { name: "Quick action for Rose" });
  async function pick() {
    await page.getByLabel("Search actions for Rose").fill("jump");
    await dialog.getByRole("option", { name: /^Long Jump/ }).click();
    await dialog.getByLabel("Distance in feet").fill("11");
    await expect(dialog.getByRole("button", { name: "Long Jump", exact: true })).toBeDisabled();
    await dialog.getByLabel("Approach").selectOption("fresh");
    await expect(dialog).toContainText("Cost 21 ft");
  }
  await pick();
  await dialog.getByText(/Obstacle check/).click();
  const check = page.waitForResponse(r => r.url().includes("/travel?"));
  await dialog.getByRole("button", { name: /with Pole/ }).click();
  expect((await (await check).json()).roll.checkSkill).toBe("athletics");
  await expect(dialog).toHaveCount(0);
  await page.getByRole("button", { name: "Open Rose" }).click();
  const movement = page.getByRole("region", { name: "Movement", exact: true });
  await movement.getByLabel("Movement choice").selectOption("high");
  await movement.getByLabel("Height in inches").fill("72");
  await expect(movement).toContainText("Extended reach 10 ft");
  await movement.getByRole("button", { name: "High Jump", exact: true }).click();
  await expect(movement).toContainText("1 ft spent");
  await page.reload();
  await pick();
  await dialog.getByLabel("Land in Difficult Terrain").check();
  const landing = page.waitForResponse(r => r.url().includes("/travel?"));
  await dialog.getByRole("button", { name: "Long Jump", exact: true }).click();
  expect((await (await landing).json()).roll.checkSkill).toBe("acrobatics");
  await expect(dialog).toHaveCount(0);
  await page.reload();
  await page.getByRole("button", { name: "Open Rose" }).click();
  await expect(movement).toContainText("22 ft spent");
});

test("a Thief can switch the jump limit to Dexterity", async ({ page, request }) => {
  expect((await request.post("/api/rooms/thief-jump/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  })).ok()).toBeTruthy();
  await page.goto("/thief-jump/player=player-1/sheet");
  await page.getByLabel("Search actions for Rose").fill("high jump");
  const dialog = page.getByRole("dialog", { name: "Quick action for Rose" });
  await dialog.getByRole("option", { name: /^High Jump/ }).click();
  await expect(dialog).toContainText("Strength limit 2 ft");
  await dialog.getByLabel("Use Dexterity").check();
  await expect(dialog).toContainText("Dexterity limit 1 ft");
  await dialog.getByRole("button", { name: "High Jump", exact: true }).click();
  await expect(dialog).toHaveCount(0);
});
