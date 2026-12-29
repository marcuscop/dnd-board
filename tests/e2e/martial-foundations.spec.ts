import { expect, test } from "@playwright/test";

test("authored martial classes share the sheet, AC selector and Initiative setup", async ({ page, context }) => {
  const owner = await context.newPage();
  await page.goto("/martial-foundations/player=dm/sheet");
  await owner.goto("/martial-foundations/player=player-1/sheet");
  const open = owner.getByRole("button", { name: "Open Rose" });
  await open.click();
  const ac = owner.getByLabel("Armor Class calculation");
  await ac.selectOption("barbarianDefense");
  await expect(ac).toHaveValue("barbarianDefense");
  await owner.reload();
  await open.click();
  await expect(ac).toHaveValue("barbarianDefense");
  await ac.selectOption("monkDefense");
  await expect(ac).toHaveValue("monkDefense");
  for (const [name, count] of [["Rage", 4], ["Focus Points", 3]] as const) {
    const balance = owner.locator(".charge").filter({ hasText: name });
    await expect(balance).toHaveText(name + " " + count + "/" + count);
    const spend = owner.locator(".resource-row").filter({ has: owner.getByText(name, { exact: true }) })
      .getByRole("button", { name: "-", exact: true });
    for (let i = 1; i <= 2; i++) {
      await spend.click();
      await expect(balance).toHaveText(name + " " + (count - i) + "/" + count);
    }
  }
  await page.getByRole("button", { name: "Short Rest", exact: true }).click();
  await page.getByRole("button", { name: "Complete Rest" }).click();
  await expect(owner.locator(".sheet-charges")).toContainText("Rage 3/4");
  await expect(owner.locator(".sheet-charges")).toContainText("Focus Points 3/3");
  await page.getByRole("button", { name: "Encounter", exact: true }).click();
  const setup = page.getByRole("dialog", { name: "Encounter setup" });
  await setup.locator(".encounter-participant-picker").getByRole("checkbox", { name: "Rose", exact: true }).check();
  await setup.getByRole("button", { name: "Roll Initiative" }).click();
  await expect(setup).toContainText("Rose · Advantage from Feral Instinct");
});
