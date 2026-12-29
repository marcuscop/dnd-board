import { expect, test } from "@playwright/test";

test("light one Torch, wield it and target a card, then snuff it", async ({page, request}) => {
  const base = "/api/rooms/torch";
  for (const item of ["candles", "torches", "tinderbox"]) {
    expect((await request.post(base + "/sheet/player-1/inventory?playerKey=dm", {
      data: {action: "grant", item}
    })).ok()).toBeTruthy();
  }
  await page.goto("/torch/player=player-1/sheet");
  const search = page.getByLabel("Search actions for Rose");
  const quick = page.getByRole("dialog", {name: "Quick action for Rose"});
  await search.fill("torch");
  await quick.getByRole("option", {name: /^Lighting/}).click();
  await expect(quick).toContainText("5 ft bright + 5 ft dim · radius");
  const torch = page.getByRole("group", {name: /^Torches/});
  await expect(torch).toContainText("01:00:00 left");
  await torch.getByLabel(/Confirm access/).check();
  await torch.getByText(/Light with Tinderbox/).click();
  const card = page.locator('[data-roll-drop-sheet-id="player-1"]');
  await expect(card).toContainText("20 ft bright + 20 ft dim · radius");
  const open = page.getByRole("button", {name: "Open Rose"});
  await open.click();
  const equip = page.locator(".equipment-row").filter({hasText: "Torches"}).locator("select");
  await equip.selectOption("offHand");
  await expect(equip).toHaveValue("offHand");
  await page.keyboard.press("Escape");
  await search.fill("torch");
  await quick.getByRole("option", {name: /^Torch\b/}).click();
  await page.getByRole("button", {name: "Target Guard"}).click();
  const response = page.waitForResponse(r => r.url().includes("/rolls/attack?"));
  await quick.getByRole("button", {name: "Confirm action"}).click();
  const strike = await response;
  expect(strike.ok()).toBeTruthy();
  expect(new URL(strike.url()).searchParams.get("targets")).toBe('["player-2"]');
  await page.reload();
  await open.click();
  await page.locator("summary").filter({hasText: /^Lighting/}).click();
  await torch.getByLabel(/Confirm access/).check();
  await torch.getByText(/Snuff ·/).click();
  await expect(torch).toContainText("Unlit · 01:00:00");
  await expect(card).not.toContainText("20 ft bright");
});
