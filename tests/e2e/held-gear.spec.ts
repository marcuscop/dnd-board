import { expect, test } from "@playwright/test";

test("DM grants a Sentinel Shield and both views follow active grips", async ({ page, context }) => {
  const owner = await context.newPage();
  await page.goto("/held-gear/player=dm/sheet");
  await owner.goto("/held-gear/player=player-1/sheet");
  for (const view of [page, owner]) {
    await view.getByRole("button", { name: "Open Rose" }).click();
  }
  const perception = (view: typeof page) => view.locator(".compact-list span").filter({ hasText: /^Perception \d+$/ });
  await expect(perception(owner)).toHaveText("Perception 10");
  await page.getByText("DM · Grant equipment").click();
  await page.getByLabel("Equipment to grant").selectOption("sentinelShield");
  await page.getByRole("button", { name: "Grant item" }).click();
  const shield = owner.locator(".equipment-row").filter({ hasText: "Sentinel Shield" });
  const rod = owner.locator(".equipment-row").filter({ hasText: "Rod of Alertness" });
  await expect(shield).toContainText("Don or doff with Utilize");
  await shield.locator("select").selectOption("offHand");
  await expect(perception(page)).toHaveText("Perception 15");
  await rod.locator("select").selectOption("mainHand");
  await expect(rod.locator("select")).toHaveValue("mainHand");
  await expect(perception(owner)).toHaveText("Perception 15");
  await page.getByRole("button", { name: "Back to sheets" }).click();
  await page.getByRole("button", { name: "Encounter", exact: true }).click();
  const setup = page.getByRole("dialog", { name: "Encounter setup" });
  await setup.locator(".encounter-participant-picker").getByRole("checkbox", { name: "Rose", exact: true }).check();
  await setup.getByRole("button", { name: "Roll Initiative" }).click();
  await expect(setup).toContainText("Rose · Advantage from Rod of Alertness, Sentinel Shield");
  await shield.locator("select").selectOption("carried");
  await expect(shield.locator("select")).toHaveValue("carried");
  await expect(perception(owner)).toHaveText("Perception 15");
  await rod.locator("select").selectOption("carried");
  await expect(perception(owner)).toHaveText("Perception 10");
  await owner.reload();
  await owner.getByRole("button", { name: "Open Rose" }).click();
  await expect(perception(owner)).toHaveText("Perception 10");
});
