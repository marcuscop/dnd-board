import { expect, test } from "@playwright/test";

test("review Oil, coat without igniting and confirm elapsed time after reload", async ({page, context, request}) => {
  const base = "/api/rooms/oil";
  expect((await request.post(base + "/sheet/player-1/inventory?playerKey=dm", {
    data: {action: "grant", item: "oil"}
  })).ok()).toBeTruthy();
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=adjudication")).ok()).toBeTruthy();
  const dm = await context.newPage();
  const defender = await context.newPage();
  await dm.goto("/oil/player=dm/sheet");
  await defender.goto("/oil/player=player-2/sheet");
  await page.goto("/oil/player=player-1/sheet");
  await page.getByLabel("Search actions for Rose").fill("oil");
  const quick = page.getByRole("dialog", {name: "Quick action for Rose"});
  await quick.getByRole("option", {name: /^Throw Oil/}).click();
  await expect(quick).toContainText("coats the target for 1 minute");
  const card = page.getByRole("button", {name: "Target Guard"});
  await card.click();
  await expect(card).toHaveAttribute("aria-pressed", "true");
  await quick.getByLabel("Distance in feet").fill("20");
  await quick.getByLabel(/known target and clear path/).check();
  await quick.getByRole("button", {name: "Send to DM"}).click();
  const review = dm.getByRole("article", {name: "Pending action"});
  await expect(review).toContainText("Oil → Guard · 20 ft · DC 11 Dexterity");
  await review.getByRole("button", {name: "Approve"}).click();
  const save = defender.getByRole("region", {name: "Saving throw for Guard"});
  await save.getByRole("button", {name: "Fail without rolling"}).click();
  const guard = page.locator('[data-roll-drop-sheet-id="player-2"]');
  const badge = guard.locator(".condition-pill").filter({hasText: "Oil · +5 Fire"});
  await expect(badge).toBeVisible();
  await expect(guard).toContainText("HP 100/100");
  await expect(guard).not.toContainText("Burning");
  await page.reload();
  await expect(badge).toBeVisible();
  await defender.getByRole("button", {name: "Open Guard"}).click();
  await expect(defender.getByText(/Dries after 1 minute/)).toBeVisible();
  await expect(defender.getByRole("button", {name: "Confirm Oil has dried"})).toHaveCount(0);
  await dm.getByRole("button", {name: "Open Guard"}).click();
  const exposure = dm.getByLabel("Guard character sheet").locator("summary").filter({hasText: /^Water exposure/});
  await expect(exposure).toHaveCount(1);
  const dry = dm.getByRole("button", {name: "Confirm Oil has dried"});
  await dry.click();
  await expect(dry).toHaveCount(0);
  await expect(exposure).toHaveCount(1);
  await expect(badge).toHaveCount(0);
});
