import { expect, test } from "@playwright/test";

test("combined Spellcasting levels unlock two ordinary third-level slots alongside Pact Magic", async ({ page }) => {
  const open = async () => {
    await page.goto("/combined-slots/player=player-1/sheet");
    await page.getByRole("button", { name: "Open Mara" }).click();
  };
  const cost = page.getByLabel("Casting cost for Burning Hands (Magic Initiate)");
  const ordinary = cost.locator('option[value="3"]');
  for (let cast = 0; cast < 2; cast++) {
    await open();
    await expect(ordinary).toHaveText("L3");
    await cost.selectOption("3");
    const response = page.waitForResponse(r => new URL(r.url()).pathname.endsWith("/burningHands/rolls/damage"));
    await page.getByRole("button", { name: "Damage", exact: true }).click();
    expect((await (await response).json()).roll.die).toBe("5d6");
  }
  await open();
  await expect(ordinary).toHaveCount(0);
  await expect(cost.locator('option[value="pact-3"]')).toHaveText("Pact Magic · L3");
  await expect(cost.locator('option[value="0"]')).toContainText("1 left");
});
