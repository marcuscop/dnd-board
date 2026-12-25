import { expect, test } from "@playwright/test";

test("two preparations of Fire Bolt cast from their own spell rows", async ({ page }) => {
  await page.goto("/spell-sources/player=player-1/sheet");
  await page.getByRole("button", { name: "Open Mara" }).click();
  for (const [source, modifier] of [["Wizard", 7], ["Sorcerer", 4]] as const) {
    const row = page.locator(".spell-row").filter({ hasText: `${source} · Cantrip` });
    const response = page.waitForResponse(r => r.url().includes("/rolls/damage") && r.request().method() === "POST");
    await row.getByRole("button", { name: "Cast", exact: true }).click();
    expect((await (await response).json()).roll.modifier).toBe(modifier);
  }
});

test("a spent free cast requires the player to select a slot", async ({ page }) => {
  await page.goto("/spell-sources/player=player-1/sheet");
  await page.getByRole("button", { name: "Open Mara" }).click();
  const cost = page.getByLabel("Casting cost for Burning Hands (Magic Initiate)");
  const damage = page.locator(".spell-row").filter({ hasText: "Burning Hands" }).getByRole("button", { name: "Damage", exact: true });
  await expect(cost).toHaveValue("0");
  await damage.click();
  await expect(damage).toBeDisabled();
  await cost.selectOption("1");
  const result = page.waitForResponse(r => r.url().includes("spellSlotLevel=1") && r.request().method() === "POST");
  await damage.click();
  expect((await result).ok()).toBe(true);
});

test("the remaining darts stay available after spending the free cast", async ({ page }) => {
  await page.goto("/spell-parts/player=player-1/sheet");
  const open = page.getByRole("button", { name: "Open Mara" });
  await open.click();
  const dart = (number: number) => page.getByRole("button", { name: `Dart ${number}`, exact: true });
  await dart(2).click();
  await expect(dart(2)).toBeDisabled();
  await page.reload();
  await open.click();
  await expect(dart(2)).toBeDisabled();
  await dart(1).click();
  await expect(dart(1)).toBeDisabled();
  await dart(3).click();
  await expect(dart(3)).toBeDisabled();
  await expect(page.getByLabel("Casting cost for Magic Missile (Magic Initiate)")).toBeEnabled();
});

test("spending a slot keeps the other paid darts available across reload", async ({ page, request }) => {
  const base = "/api/rooms/slot-turn";
  const start = await request.post(base + "/encounter?playerKey=dm", {
    data: [{ participantId: "player-1", initiative: 16 }]
  });
  expect(start.ok()).toBeTruthy();
  await page.goto("/slot-turn/player=player-1/sheet");
  const open = page.getByRole("button", { name: "Open Mara" });
  const cost = page.getByLabel("Casting cost for Magic Missile (Magic Initiate)");
  const dart = (n: number) => page.getByRole("button", { name: `Dart ${n}`, exact: true });
  const notice = page.locator(".encounter-turn-notice");
  await open.click();
  await expect(notice).toContainText("Current turn");
  await cost.selectOption("1");
  await dart(2).click();
  await expect(notice).toContainText("Spell slot used this turn");
  await page.reload();
  await open.click();
  await expect(notice).toContainText("Spell slot used this turn");
  await expect(dart(2)).toBeDisabled();
  await dart(1).click();
  await expect(dart(1)).toBeDisabled();
  await dart(3).click();
  await expect(cost).toBeEnabled();
  await expect(cost.locator('option[value="1"]')).toBeDisabled();
  await expect(cost.locator('option[value="0"]')).toBeEnabled();
});

test("Spell Recall history agrees with the live turn allowance", async ({ page, request }) => {
  const base = "/api/rooms/recall";
  const start = await request.post(base + "/encounter?playerKey=dm", {
    data: [{ participantId: "player-1", initiative: 16 }]
  });
  expect(start.ok()).toBeTruthy();
  await page.goto("/recall/player=player-1/sheet");
  await page.getByRole("button", { name: "Open Mara" }).click();
  await page.getByLabel("Casting cost for Burning Hands (Magic Initiate)").selectOption("2");
  const response = page.waitForResponse(r => r.url().includes("spellSlotLevel=2") && r.request().method() === "POST");
  await page.locator(".spell-row").filter({ hasText: "Burning Hands" }).getByRole("button", { name: "Damage", exact: true }).click();
  expect((await response).ok()).toBeTruthy();
  const data = await (await request.get(base + "/sheet/player-1?playerKey=dm")).json();
  const preserved = data.sheet.resources.find((r: { spellSlotLevel?: number }) => r.spellSlotLevel === 2).currentUses === 3;
  const notice = page.locator(".encounter-turn-notice");
  await expect(notice).toContainText("Current turn");
  if (preserved) await expect(notice).not.toContainText("Spell slot used this turn");
  else await expect(notice).toContainText("Spell slot used this turn");
  await page.goto("/recall/player=dm/sheet");
  await page.getByRole("button", { name: "Campaign history", exact: true }).click();
  await expect(page.getByRole("dialog", { name: "Campaign history" })).toContainText(
    "Boon of Spell Recall · Level 2 slot · " + (preserved ? "preserved" : "no match")
  );
});
