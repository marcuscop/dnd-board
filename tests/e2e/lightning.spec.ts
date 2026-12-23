import { expect, test } from "@playwright/test";

test("Call Lightning keeps its storm and upcast after reload with no fourth level slot left", async ({ page, request }) => {
  const open = async () => {
    await page.goto("/lightning/player=dm/sheet");
    await page.getByRole("button", { name: "Open Rose" }).click();
  };
  await open();
  const cast = page.getByRole("button", { name: "Cast Call Lightning", exact: true });
  await expect(cast).toBeDisabled();
  await expect(page.getByText(/Include every creature within 5 ft/)).toBeVisible();
  await page.getByLabel(/Casting cost for Call Lightning/).selectOption({ label: "L4" });
  await page.getByLabel("Weather at casting").selectOption("storm");
  await page.getByLabel(/I confirm the components/).check();
  await cast.click();
  await expect(page.getByText(/Level 4 · Existing storm · 1 strike/)).toBeVisible();
  await open();
  const again = page.getByRole("button", { name: /Strike again/ });
  await expect(again).toBeDisabled();
  await page.getByLabel(/I can see the same/).check();
  await again.click();
  await expect(page.getByText(/Level 4 · Existing storm · 2 strikes/)).toBeVisible();
  const result = await request.get("/api/rooms/lightning/sheet?playerKey=dm");
  const state = await result.json();
  expect(state.pendingRolls[0].die).toBe("5d10");
  expect(state.sheets[0].resources.find((r: { spellSlotLevel?: number }) => r.spellSlotLevel === 4).currentUses).toBe(0);
  await page.getByRole("button", { name: "End Call Lightning" }).click();
  await expect(again).toHaveCount(0);
});
