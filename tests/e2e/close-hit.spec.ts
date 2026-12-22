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
    await roll.hover();
    const source = await roll.boundingBox();
    if (!source) throw new Error("No pending roll to drag");
    const destination = await marina.boundingBox();
    if (!destination) throw new Error("Target left the sheet");
    if (preserve) await page.keyboard.down("Shift");
    await page.mouse.down();
    try {
      // Move toward the destination far enough for Chromium to initiate a native drag.
      await page.mouse.move(
        (source.x + source.width / 2 + destination.x + destination.width / 2) / 2,
        (source.y + source.height / 2 + destination.y + destination.height / 2) / 2,
        { steps: 10 }
      );
      await expect(card).toHaveClass(/drop-ready/);
      const target = await marina.boundingBox();
      if (!target) throw new Error("Target left the sheet");
      await page.mouse.move(target.x + target.width / 2, target.y + target.height / 2, { steps: 12 });
      if (!preserve) await expect(card).toHaveClass(/drop-target/);
    } finally {
      await page.mouse.up();
      if (preserve) await page.keyboard.up("Shift");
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
