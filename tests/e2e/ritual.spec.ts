import { expect, test } from "@playwright/test";

test("choose ritual or worn item, recover casting after reload", async ({ page }) => {
  const open = async () => {
    await page.goto("/ritual/player=player-1/sheet");
    await page.getByRole("button", { name: "Open Mara" }).click();
  };
  await open();
  const source = page.getByLabel("Casting source");
  await source.selectOption({ label: "Comprehend Languages · Ritual" });
  await expect(page.getByText(/pinch of soot and salt/)).toBeVisible();
  await expect(page.getByText(/speech you hear/)).toBeVisible();
  await page.getByRole("button", { name: /Cast · .*Ritual/ }).click();
  await expect(page.getByText(/Ritual in progress/)).toBeVisible();
  await open();
  await page.getByRole("button", { name: /Finish after/ }).click();
  await expect(page.getByText(/Ritual in progress/)).toHaveCount(0);
  await source.selectOption({ label: "Comprehend Languages · Helm of Comprehending Languages" });
  await expect(page.getByText(/No components or spell slot/)).toBeVisible();
  await expect(page.getByText(/pinch of soot and salt/)).toHaveCount(0);
  await page.getByRole("button", { name: /Cast · .*Helm/ }).click();
  await expect(page.getByRole("status").filter({ hasText: /Helm.*literal/ })).toBeVisible();
});
