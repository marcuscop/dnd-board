import { expect, test } from "@playwright/test";

test("the DM decides distance separately for each attack drop, including Shift drops", async ({ page }) => {
  await page.goto("/close-hit/player=dm/sheet");
  await page.getByRole("button", { name: "Open Scout" }).click();
  const row = page.locator(".attack-actions").filter({ hasText: "Unarmed Strike" });
  // The socket may show the roll before the attack's HTTP sheet refresh finishes.
  const sheetRefresh = () => page.waitForResponse(r => new URL(r.url()).pathname.endsWith("/close-hit/sheet"));
  const initialRefresh = sheetRefresh();
  await row.getByRole("button", { name: "Attack", exact: true }).click();
  await (await initialRefresh).finished();
  await expect(row.locator(".roll-card.draggable")).toBeVisible();
  await page.getByRole("button", { name: "Back to sheets" }).click();

  await expect(page.locator(".sheet-sections")).toHaveAttribute("aria-busy", "false");
  const roll = page.locator(".sheet-card .roll-card.draggable");
  const marina = page.getByRole("button", { name: "Open Marina" });
  const dialog = page.getByRole("dialog", { name: "Is the attacker within 5 feet of Marina?" });
  const resolutions: URLSearchParams[] = [];
  page.on("request", request => {
    const url = new URL(request.url());
    if (url.pathname.endsWith("/resolve")) resolutions.push(url.searchParams);
  });

  // Wait for the sheet to accept a drag before releasing it, including after a preserved roll refresh.
  const drop = async (preserve = false) => {
    const card = page.locator(".sheet-card").filter({ has: marina });
    if (preserve) {
      // Shift uses the app's pointer handler and hit testing under the ghost.
      await roll.hover();
      await page.keyboard.down("Shift");
      try {
        await page.mouse.down();
        await expect(card).toHaveClass(/drop-ready/);
        await marina.hover();
      } finally {
        await page.mouse.up();
        await page.keyboard.up("Shift");
      }
    } else {
      // Exercise HTML drag and drop without depending on a native drag threshold in headless Chromium.
      const dataTransfer = await page.evaluateHandle(() => new DataTransfer());
      try {
        await roll.dispatchEvent("dragstart", { dataTransfer });
        await expect(card).toHaveClass(/drop-ready/);
        await expect(roll).toHaveClass(/drag-source-hidden/);
        await marina.dispatchEvent("dragenter", { dataTransfer });
        await marina.dispatchEvent("dragover", { dataTransfer });
        await expect(card).toHaveClass(/drop-target/);
        await marina.dispatchEvent("drop", { dataTransfer });
      } finally {
        await roll.dispatchEvent("dragend", { dataTransfer });
        await dataTransfer.dispose();
      }
    }
    await expect(dialog).toBeVisible();
  };

  await drop();
  await expect(dialog).toContainText("The attack still has to hit");
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await expect(dialog).toBeHidden();
  expect(resolutions).toHaveLength(0);

  for (const close of [false, true]) {
    await drop(!close);
    const refresh = sheetRefresh();
    const response = page.waitForResponse(r => new URL(r.url()).pathname.endsWith("/resolve"));
    await dialog.getByRole("button", { name: close ? "Within 5 feet" : "Farther away" }).click();
    expect((await response).ok()).toBeTruthy();
    await (await refresh).finished();
    await expect(page.locator(".sheet-sections")).toHaveAttribute("aria-busy", "false");
    const params = resolutions.at(-1)!;
    expect(params.get("withinFiveFeet")).toBe(String(close));
    expect(params.get("preserveRoll")).toBe(String(!close));
  }
  expect(resolutions).toHaveLength(2);
  await expect(roll).toHaveCount(0);
});
