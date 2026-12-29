import { expect, test } from "@playwright/test";

test("hover prevents flight loss and liquid entry spends the falling creature's Reaction", async ({ page, request }) => {
  const base = "/api/rooms/fall";
  const initiative = await request.post(base + "/encounter?playerKey=dm", {
    data: [2, 1].map(i => ({ participantId: "player-" + i, initiative: 20 + i }))
  });
  expect(initiative.ok()).toBeTruthy();
  expect((await request.post(base + "/sheet/player-1/conditions/prone?playerKey=dm&active=true")).ok()).toBeTruthy();
  await page.goto("/fall/player=player-1/sheet");
  const dialog = page.getByRole("dialog", { name: "Quick action for Rose" });
  await page.getByLabel("Search actions for Rose").fill("fall");
  await dialog.getByRole("option", { name: /^Resolve fall/ }).click();
  await dialog.getByLabel("Cause").selectOption("hover");
  await expect(dialog).toContainText("stay aloft");
  await expect(dialog.getByRole("button", { name: "Resolve landing" })).toHaveCount(0);
  await dialog.getByLabel("Cause").selectOption("flight");
  await expect(dialog).toContainText("Prone · resolve one fall");
  await dialog.getByLabel("Feet fallen").fill("400");
  await expect(dialog).toContainText("20d6 Bludgeoning");
  await dialog.getByLabel("Feet fallen").fill("20");
  await dialog.getByRole("combobox", { name: "Landing" }).selectOption("athletics");
  await expect(dialog).toContainText("DC 15 for half damage");
  const response = page.waitForResponse(r => r.url().includes("/fall?"));
  await dialog.getByRole("button", { name: "Resolve landing" }).click();
  const result = await (await response).json();
  expect(result.roll.dice).toHaveLength(2);
  expect(typeof result.entryCheck).toBe("boolean");
  await expect(dialog).toHaveCount(0);
  await page.reload();
  await page.getByRole("button", { name: "Open Rose" }).click();
  await page.locator("summary").filter({ hasText: "Resolve fall" }).click();
  const control = page.getByRole("group", { name: /Resolve fall · Rose/ });
  await control.getByLabel("Cause").selectOption("other");
  await expect(control.locator('option[value="acrobatics"]')).toHaveJSProperty("disabled", true);
  await control.getByLabel("Feet fallen").fill("9");
  await expect(control).toContainText("No damage");
  await page.route("**/api/rooms/fall/sheet?*", route => route.abort());
  const { encounter } = await initiative.json();
  expect((await request.post(base + "/encounter/advance?playerKey=dm&turnId=" + encounter.turnId)).ok()).toBeTruthy();
  await expect(control.locator('option[value="acrobatics"]')).toHaveJSProperty("disabled", false);
});
