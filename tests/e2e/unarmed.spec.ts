import { expect, test } from "@playwright/test";

test("a basic unarmed strike shows fixed damage and rolls only the attack die", async ({ page }) => {
  await page.goto("/unarmed/player=player-1/sheet");
  await page.getByRole("button", { name: "Open Scout" }).click();
  const row = page.locator(".attack-actions").filter({ hasText: "Unarmed Strike" });
  await expect(row).toContainText("Strength · 1 Bludgeoning");
  const result = page.waitForResponse(r => r.url().includes("/rolls/attack") && r.request().method() === "POST");
  await row.getByRole("button", { name: "Attack", exact: true }).click();
  const { roll } = await (await result).json();
  expect(roll.modifier).toBe(4);
  expect(roll.damageComponents[0]).toMatchObject({ total: 3, dice: [] });
  await expect(row).not.toContainText("0d4");
});

test("a defender can concede a grapple, see escape choices, and resist a shove", async ({ page, context }) => {
  const room = "/grapple";
  const dm = await context.newPage();
  await dm.goto(`${room}/player=dm/sheet`);
  await dm.getByRole("button", { name: "Open Scout" }).click();
  await page.goto(`${room}/player=player-2/sheet`);
  await page.getByRole("button", { name: "Open Marina" }).click();

  const actions = dm.getByRole("group", { name: "Unarmed strike options" });
  const choice = page.getByRole("region", { name: "Saving throw for Marina" });
  await actions.getByLabel("Unarmed strike target").selectOption({ label: "Marina" });
  await actions.getByRole("button", { name: "Grapple", exact: true }).click();
  await expect(choice.getByRole("button", { name: "Roll Strength" })).toBeVisible();
  await choice.getByRole("button", { name: "Fail without rolling" }).click();
  await expect(actions).toContainText("Holding Marina");
  await expect(page.getByRole("button", { name: "Escape with Athletics" })).toBeEnabled();
  const escape = page.getByRole("button", { name: "Escape with Acrobatics" });
  await expect(escape).toBeEnabled();
  await actions.getByRole("button", { name: "Release", exact: true }).click();
  await expect(escape).toHaveCount(0);
  await actions.getByRole("button", { name: "Shove prone" }).click();
  const roll = page.waitForResponse(response => response.url().includes("/save-choices/") &&
    new URL(response.url()).searchParams.get("ability") === "dexterity");
  await choice.getByRole("button", { name: "Roll Dexterity" }).click();
  expect((await roll).ok()).toBeTruthy();
  await expect(choice).toHaveCount(0);
});
