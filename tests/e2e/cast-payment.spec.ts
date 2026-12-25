import { expect, test } from "@playwright/test";

test("Pact darts retain their pool, source and remaining parts after reload", async ({ page }) => {
  await page.goto("/pact-parts/player=player-1/sheet");
  const open = page.getByRole("button", { name: "Open Mara" });
  await open.click();
  const cost = page.getByLabel("Casting cost for Magic Missile (Magic Initiate)");
  await expect(cost.locator('option[value="3"]')).toHaveText("L3");
  await cost.selectOption({ label: "Pact Magic · L3" });
  const dart = (n: number) => page.getByRole("button", { name: "Dart " + n, exact: true });
  await dart(5).click();
  await expect(cost).toBeDisabled();
  await page.reload();
  await open.click();
  await expect(cost).toHaveValue("pact-3");
  await expect(dart(5)).toBeDisabled();
  for (const n of [2, 3, 1, 4]) {
    await dart(n).click();
    if (n !== 4) await expect(dart(n)).toBeDisabled();
  }
  await expect(cost).toBeEnabled();
  await expect(cost.locator('option[value="0"]')).toContainText("1 left");
});

test("Pact Mark lasts eight hours and depletion requires a new choice", async ({ page }) => {
  await page.goto("/pact-mark/player=dm/sheet");
  await page.getByRole("button", { name: "Open Rose" }).click();
  const cost = page.getByLabel(/Casting cost for Hunter/);
  await cost.selectOption("pact-3");
  const target = page.getByLabel("Mark target");
  await target.selectOption({ label: "Guard" });
  await page.getByRole("button", { name: "Cast mark", exact: true }).click();
  await expect(page.getByText(/Up to 8 h/)).toBeVisible();
  await expect(target).toHaveValue("");
  await target.selectOption({ label: "Guard" });
  const recast = page.getByRole("button", { name: "Recast mark" });
  await recast.click();
  await expect(cost).toHaveValue("");
  await expect(cost.locator('option[value="0"]')).toContainText("3 left");
  await target.selectOption({ label: "Guard" });
  await expect(recast).toBeDisabled();
  await cost.selectOption("0");
  await expect(recast).toBeEnabled();
});
