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
