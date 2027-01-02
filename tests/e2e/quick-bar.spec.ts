import { expect, test } from "@playwright/test";

test("a player declares one Fireball for two creatures from the quick bar", async ({ page }) => {
  await page.goto("/declare/player=player-1/sheet");
  const card = page.locator('[data-roll-drop-sheet-id="player-1"]');
  const height = await card.evaluate(el => el.clientHeight);
  await page.getByLabel("Search actions for Merlin").fill("frbll");
  const dialog = page.getByRole("dialog", { name: "Quick action for Merlin" });
  const search = dialog.getByRole("combobox", { name: "Find an action" });
  await expect(dialog.getByRole("option").first()).toContainText("Fireball");
  expect(await card.evaluate(el => el.clientHeight)).toBe(height);
  await search.fill("frbll @Grunt 1");
  await dialog.getByRole("button", { name: "Favorite Fireball" }).click();
  await search.press("Enter");
  await expect(dialog.getByLabel("Casting cost")).toHaveValue("3");
  await expect(dialog.getByRole("button", { name: /Grunt 1/, pressed: true })).toBeVisible();
  const second = page.getByRole("button", { name: "Target Grunt 2" });
  await expect(page.locator(".sheet-shell")).toHaveAttribute("data-choosing", "true");
  await second.click();
  await expect(second).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(".sheet-card[data-selected]")).toHaveCount(2);
  await second.click();
  await expect(page.locator(".sheet-card[data-selected]")).toHaveCount(1);
  await second.click();
  const response = page.waitForResponse(r => new URL(r.url()).pathname.endsWith("/spells/fireball/rolls/damage"));
  await dialog.getByRole("button", { name: "Confirm action" }).click();
  const cast = await response;
  expect(cast.ok()).toBeTruthy();
  const params = new URL(cast.url()).searchParams;
  expect(params.get("targets")).toBe(JSON.stringify(["player-2", "player-3"]));
  expect(params.get("spellSlotLevel")).toBe("3");
  await expect(dialog).not.toBeVisible();
  const state = await (await page.request.get("/api/rooms/declare/sheet?playerKey=dm")).json();
  expect(state.sheets[0].hp.current).toBe(40);
  expect(state.sheets[1].hp.current).toBeLessThan(100);
  expect(state.sheets[2].hp.current).toBeLessThan(100);
  const damage = card.locator(".roll-card");
  await expect(damage).toHaveCount(1);
  await expect(damage).not.toHaveClass(/draggable/);
  await expect(damage.getByRole("img", { name: "Damage" })).toBeVisible();
  await expect(damage.locator(".roll-targets")).toHaveText("Targets · Grunt 1, Grunt 2");
  await expect(damage).not.toContainText(/Success|Failure|passes|fails/i);
  for (const target of ["player-2", "player-3"]) {
    const save = page.locator(`[data-roll-drop-sheet-id="${target}"] .roll-card`).first();
    await expect(save.getByRole("img", { name: "Saving throw" })).toBeVisible();
    const passed = state.pendingRolls.find((r: {tokenId:string}) => r.tokenId === target).testSucceeded;
    await expect(save.getByText(passed ? "Success" : "Failure", { exact: true }))
      .toHaveCSS("color", passed ? "rgb(128, 231, 162)" : "rgb(255, 137, 137)");
  }
  await card.getByRole("button", { name: "Clear Rolls" }).click();
  await expect(damage).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole("searchbox", { name: "Search actions for Merlin" })).toBeVisible();
  await expect(damage).toHaveCount(0);
  await page.keyboard.press("/");
  await expect(dialog.getByRole("option").first()).toContainText("Fireball");
  await expect(dialog.getByRole("button", { name: "Favorite Fireball", pressed: true })).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Open Merlin" }).click();
  await page.keyboard.press("/");
  const top = page.locator(".sheet-popup .popup-actions");
  await expect(top.getByLabel("Find an action")).toHaveValue("");
  await expect(dialog).toHaveCount(0);
  await page.keyboard.press("Escape");
  await expect(top.getByLabel("Search actions for Merlin")).toBeVisible();
  await expect(page.locator(".sheet-popup:modal")).toHaveCount(1);
  const spell = page.locator(".spell-row").filter({ hasText: "Fireball" });
  await spell.getByRole("button", { name: "Quick action…" }).click();
  await expect(dialog.getByRole("heading", { name: "Fireball" })).toBeVisible();
  await expect(dialog.getByLabel("Casting cost")).toHaveValue("3");
  await expect(dialog.getByLabel("Find a target")).toBeFocused();
});

test("slash badge opens search from the card and the expanded sheet", async ({ page }) => {
  await page.goto("/declare/player=player-1/sheet");
  const input = page.getByRole("searchbox", { name: "Search actions for Merlin" });
  const badge = page.locator(".quick-search kbd");
  const active = page.getByLabel("Find an action");
  for (const expanded of [false, true]) {
    if (expanded) await page.getByRole("button", { name: "Open Merlin" }).click();
    await expect(input).toHaveAttribute("placeholder", "Quick search…");
    await expect(badge).toHaveText("/");
    await expect(badge).toBeVisible();
    await expect(page.getByRole("button", { name: "Quick action for Merlin" })).toHaveCount(0);
    const bounds = (await input.boundingBox())!;
    const key = (await badge.boundingBox())!;
    expect(bounds.x + bounds.width - key.x - key.width).toBeCloseTo(9, 0);
    await input.click({ position: { x: bounds.width - 16, y: 16 } });
    await expect(active).toBeFocused();
    if (expanded) {
      await expect(page.locator("dialog:modal")).toHaveCount(1);
      await expect(page.locator(".popup-actions [role=listbox]")).toBeVisible();
      expect((await active.boundingBox())!.y).toBeCloseTo(bounds.y, 0);
    }
    await expect(badge).toHaveCount(0);
    await active.fill("frbll");
    await expect(page.getByRole("option").first()).toContainText("Fireball");
    await active.press("Escape");
    await expect(input).toBeVisible();
    await expect(badge).toBeVisible();
    await input.fill("frbll");
    await expect(active).toHaveValue("frbll");
    if (expanded) {
      await active.press("Enter");
      const composer = page.getByRole("dialog", { name: "Quick action for Merlin" });
      await expect(composer.getByRole("heading", { name: "Fireball" })).toBeVisible();
      await composer.getByRole("button", { name: "← Back" }).click();
      await expect(active).toHaveValue("frbll");
      await expect(page.locator("dialog:modal")).toHaveCount(1);
    }
    await active.press("Escape");
  }
});

test("the DM can block voice while a player has a verbal spell open", async ({ page, context }) => {
  const dm = await context.newPage();
  await dm.goto("/declare/player=dm/sheet");
  await dm.getByRole("button", { name: "Open Merlin" }).click();
  const voice = dm.getByRole("checkbox", { name: "Voice blocked" });
  await page.goto("/declare/player=player-1/sheet");
  await page.getByLabel("Search actions for Merlin").fill("fireball");
  const dialog = page.getByRole("dialog", { name: "Quick action for Merlin" });
  await dialog.getByRole("option").first().click();
  await expect(dialog.getByLabel("Casting cost")).toBeVisible();
  await voice.click();
  await expect(voice).toBeChecked();
  await expect(dialog).toContainText("Verbal component requires a normal speaking voice");
  await expect(dialog.getByRole("button", { name: "Confirm action" })).toHaveCount(0);
  await page.reload();
  await page.getByRole("button", { name: "Open Merlin" }).click();
  await expect(page.getByRole("checkbox", { name: "Voice blocked" })).toHaveCount(0);
  const row = page.locator(".spell-row").filter({ hasText: "Fireball" });
  await expect(row).toContainText("Verbal component requires a normal speaking voice");
  await voice.click();
  await expect(voice).not.toBeChecked();
  await expect(row).not.toContainText("Verbal component requires a normal speaking voice");
});
