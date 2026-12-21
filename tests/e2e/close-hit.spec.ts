import { expect, test } from "@playwright/test";

test("the DM decides distance separately for each attack drop, including Shift drops", async ({ page }) => {
  await page.goto("/close-hit/player=dm/sheet");
  await page.getByRole("button", { name: "Open Scout" }).click();
  const row = page.locator(".attack-actions").filter({ hasText: "Unarmed Strike" });
  await row.getByRole("button", { name: "Attack", exact: true }).click();
  await expect(row.locator(".roll-card.draggable")).toBeVisible();
  await page.getByRole("button", { name: "Back to sheets" }).click();

  const roll = page.locator(".sheet-card .roll-card.draggable");
  const marina = page.getByRole("button", { name: "Open Marina" });
  const dialog = page.getByRole("dialog", { name: "Is the attacker within 5 feet of Marina?" });
  const resolutions: URLSearchParams[] = [];
  page.on("request", request => {
    const url = new URL(request.url());
    if (url.pathname.endsWith("/resolve")) resolutions.push(url.searchParams);
  });

  await roll.dragTo(marina, { steps: 12 });
  await expect(dialog).toContainText("The attack still has to hit");
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await expect(dialog).toBeHidden();
  expect(resolutions).toHaveLength(0);

  for (const close of [false, true]) {
    if (!close) await page.keyboard.down("Shift");
    await roll.dragTo(marina, { steps: 12 });
    if (!close) await page.keyboard.up("Shift");
    const response = page.waitForResponse(r => new URL(r.url()).pathname.endsWith("/resolve"));
    await dialog.getByRole("button", { name: close ? "Within 5 feet" : "Farther away" }).click();
    expect((await response).ok()).toBeTruthy();
    const params = resolutions.at(-1)!;
    expect(params.get("withinFiveFeet")).toBe(String(close));
    expect(params.get("preserveRoll")).toBe(String(!close));
  }
  expect(resolutions).toHaveLength(2);
  await expect(roll).toHaveCount(0);
});
