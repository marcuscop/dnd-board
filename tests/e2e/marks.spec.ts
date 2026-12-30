import { expect, test } from "@playwright/test";

test("a Ranger can mark, reload and end concentration", async ({ page }) => {
  await page.goto("/mark/player=dm/sheet");
  const open = async () => {
    const button = page.getByRole("button", { name: "Open Rose" });
    await button.click();
    await expect(page.getByLabel("Mark target")).toBeVisible();
  };
  await open();
  await page.getByLabel("Mark target").selectOption({ label: "Guard" });
  await page.getByRole("button", { name: "Cast mark", exact: true }).click();
  await expect(page.getByText("Marked · Guard")).toBeVisible();
  await expect(page.getByText(/Up to 1 h left/)).toBeVisible();
  await page.getByRole("button", { name: "Back to sheets" }).click();
  await page.getByRole("button", { name: "Settings" }).click();
  await page.locator("summary").filter({ hasText: "Elapsed time" }).click();
  await page.getByLabel("Minutes to advance").fill("17");
  await page.getByRole("button", { name: "Advance time" }).click();
  await expect(page.getByText("Recorded time · 17 min")).toBeVisible();
  await page.goto("/mark/player=dm/sheet");
  await open();
  await expect(page.getByText("Marked · Guard")).toBeVisible();
  await expect(page.getByText(/Up to 43 min left/)).toBeVisible();
  await page.getByRole("button", { name: "End mark" }).click();
  await expect(page.getByRole("button", { name: "Cast mark", exact: true })).toBeDisabled();
  await expect(page.getByText("Marked · Guard")).toHaveCount(0);
});
