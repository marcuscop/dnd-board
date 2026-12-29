import { expect, test } from "@playwright/test";

test("Fey opening and teleport require a card and fresh confirmation", async ({ page, request }) => {
  const base = "/api/rooms/remote-fey";
  const order = [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }));
  let { encounter } = await (await request.post(base + "/encounter?playerKey=dm", { data: order })).json();
  await page.goto("/remote-fey/player=dm/sheet");
  await expect(page.getByText("Round 1", { exact: true })).toBeVisible();
  const dialog = page.getByRole("dialog", { name: "Quick action for Rose" });
  const target = page.getByRole("button", { name: "Target Guard" });
  const search = page.getByLabel("Search actions for Rose");
  await search.fill("Conjure Fey");
  await dialog.getByRole("option", { name: /^Conjure Fey/ }).click();
  await expect(dialog).toContainText("visible unoccupied space");
  await dialog.getByLabel("Casting cost").selectOption("7");
  await target.click();
  const submit = dialog.getByRole("button", { name: /Confirm action/ });
  await expect(submit).toBeDisabled();
  await dialog.getByLabel(/confirm the components/).check();
  const opening = page.waitForResponse(r => r.url().includes("/repeat/open"));
  await submit.click();
  expect((await opening).ok()).toBeTruthy();
  await expect(dialog).toHaveCount(0);
  for (let i = 0; i < 2; i++) {
    const response = await request.post(base + "/encounter/advance", { params: { playerKey: "dm", turnId: encounter.turnId } });
    encounter = (await response.json()).encounter;
  }
  await page.reload();
  await expect(page.getByText("Round 2", { exact: true })).toBeVisible();
  await search.fill("Repeat Conjure Fey");
  await dialog.getByRole("option", { name: /Repeat Conjure Fey/ }).click();
  await expect(dialog).toContainText("Level 7 · 99 caster turns left");
  await expect(dialog).toContainText("Teleport the Fey");
  await expect(dialog.getByLabel("Move without attacking")).toHaveCount(0);
  await target.click();
  const strike = dialog.getByRole("button", { name: "Repeat attack" });
  await expect(strike).toBeDisabled();
  await dialog.getByLabel(/confirm the destination/).check();
  const repeat = page.waitForResponse(r => r.url().includes("/repeat/strike"));
  await strike.click();
  expect((await repeat).ok()).toBeTruthy();
  await expect(dialog).toHaveCount(0);
});

test("Arcane Sword alias finds the existing spell and the repeat after spending its only slot", async ({ page }) => {
  await page.goto("/remote-sword/player=dm/sheet");
  const search = page.getByLabel("Search actions for Rose");
  const dialog = page.getByRole("dialog", { name: "Quick action for Rose" });
  await search.fill("Arcane Sword");
  await dialog.getByRole("option", { name: /Mordenkainen/ }).click();
  await expect(dialog).toContainText("250 GP");
  await page.getByRole("button", { name: "Target Guard" }).click();
  await dialog.getByLabel(/confirm the components/).check();
  await dialog.getByRole("button", { name: /Confirm action/ }).click();
  await expect(dialog).toHaveCount(0);
  await search.fill("Repeat Arcane Sword");
  await dialog.getByRole("option", { name: /Repeat Mordenkainen/ }).click();
  await expect(dialog).toContainText("Move the sword up to 30 feet to a visible spot");
  await expect(dialog.getByLabel("Casting cost")).toHaveCount(0);
});
