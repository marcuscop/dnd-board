import { expect, test } from "@playwright/test";

test("throw Acid by card and preserve the other item after review", async ({page, context, request}) => {
  const base = "/api/rooms/acid";
  expect((await request.post(base + "/sheet/player-1/inventory?playerKey=dm", {
    data: {action: "grant", item: "alchemistsFire"}
  })).ok()).toBeTruthy();
  expect((await request.post(base + "/sheet/player-1/inventory?playerKey=dm", {
    data: {action: "grant", item: "acid"}
  })).ok()).toBeTruthy();
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=adjudication")).ok()).toBeTruthy();
  expect((await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({participantId: "player-" + i, initiative: 20 - i}))
  })).ok()).toBeTruthy();
  const dm = await context.newPage();
  const target = await context.newPage();
  await dm.goto("/acid/player=dm/sheet");
  await target.goto("/acid/player=player-2/sheet");
  await page.goto("/acid/player=player-1/sheet");
  const quick = page.getByRole("dialog", {name: "Quick action for Rose"});
  await page.getByLabel("Search actions for Rose").fill("vial");
  await quick.getByRole("option", {name: /^Throw Acid/}).click();
  await expect(quick.getByRole("textbox", {name: "Find a target"})).toBeEnabled();
  const guardCard = page.getByRole("button", {name: "Target Guard"});
  await guardCard.click();
  await expect(guardCard).toHaveAttribute("aria-pressed", "true");
  const submit = quick.getByRole("button", {name: "Send to DM"});
  await quick.getByLabel("Distance in feet").fill("21");
  await quick.getByLabel(/vial ready/).check();
  await expect(submit).toBeDisabled();
  await quick.getByLabel("Distance in feet").fill("20");
  await quick.getByLabel(/vial ready/).check();
  await submit.click();
  const proposal = dm.getByRole("article", {name: "Pending action"});
  await expect(proposal).toContainText("Acid → Guard · 20 ft · DC 11 Dexterity");
  await proposal.getByRole("button", {name: "Approve"}).click();
  const save = target.getByRole("region", {name: "Saving throw for Guard"});
  await expect(save).toContainText("DC 11");
  await expect(page.getByRole("region", {name: "Saving throw for Guard"})).toHaveCount(0);
  await save.getByRole("button", {name: "Fail without rolling"}).click();
  const guard = page.locator('[data-roll-drop-sheet-id="player-2"]');
  await expect(guard).toContainText("Voluntary failure");
  await expect(guard).toContainText(/HP (8[89]|9[0-8])\/100/);
  await expect(guard.locator(".condition-pill").filter({hasText:"Burning"})).toHaveCount(0);
  await page.reload();
  await page.getByRole("button", {name:"Open Rose"}).click();
  const sheet = page.getByLabel("Rose character sheet");
  await expect(sheet).toBeVisible();
  await expect(sheet.locator("summary").filter({hasText: "Throw Acid"})).toHaveCount(0);
  await expect(sheet.locator("summary").filter({hasText: "Throw Alchemist"})).toBeVisible();
});

test("throw from the sheet and show a forced failure without a d20", async ({page, request}) => {
  const base = "/api/rooms/acid-sheet/sheet/";
  expect((await request.post(base + "player-1/inventory?playerKey=dm", {
    data: {action: "grant", item: "acid"}
  })).ok()).toBeTruthy();
  expect((await request.post(base + "player-2/conditions/stunned?playerKey=dm&active=true")).ok()).toBeTruthy();
  await page.goto("/acid-sheet/player=player-1/sheet");
  await page.getByRole("button", { name: "Open Rose" }).click();
  const sheet = page.getByLabel("Rose character sheet");
  await sheet.locator("summary").filter({hasText: "Throw Acid"}).click();
  const action = sheet.getByRole("group", {name: "Throw Acid"});
  await action.getByLabel("Acid target").selectOption({label: "Guard"});
  await action.getByLabel("Distance in feet").fill("15");
  await action.getByLabel(/vial ready/).check();
  await action.getByRole("button", {name: "Confirm throw"}).click();
  await expect(action).toHaveCount(0);
  await page.getByRole("button", {name: "Back to sheets"}).click();
  const guard = page.locator('[data-roll-drop-sheet-id="player-2"]');
  await expect(guard).toContainText("Automatic failure");
  await expect(guard.locator(".die-badge")).toHaveCount(0);
  await expect(page.locator('[data-roll-drop-sheet-id="player-1"]')).toContainText("2d6 Acid");
});
