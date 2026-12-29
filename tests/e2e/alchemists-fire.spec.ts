import { expect, test } from "@playwright/test";

test("throw a flask by card, review the fixed target and let its owner fail", async ({page, context, request}) => {
  const base = "/api/rooms/flask";
  expect((await request.post(base + "/sheet/player-1/inventory?playerKey=dm", {
    data: {action: "grant", item: "alchemistsFire"}
  })).ok()).toBeTruthy();
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=adjudication")).ok()).toBeTruthy();
  expect((await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({participantId: "player-" + i, initiative: 20 - i}))
  })).ok()).toBeTruthy();
  const dm = await context.newPage();
  const target = await context.newPage();
  await dm.goto("/flask/player=dm/sheet");
  await target.goto("/flask/player=player-2/sheet");
  await page.goto("/flask/player=player-1/sheet");
  const quick = page.getByRole("dialog", {name: "Quick action for Rose"});
  await page.getByLabel("Search actions for Rose").fill("flask");
  await quick.getByRole("option", {name: /^Throw Alchemist/}).click();
  await expect(quick.getByRole("textbox", {name: "Find a target"})).toBeEnabled();
  const guardCard = page.getByRole("button", {name: "Target Guard"});
  await guardCard.click();
  await expect(guardCard).toHaveAttribute("aria-pressed", "true");
  const submit = quick.getByRole("button", {name: "Send to DM"});
  await quick.getByLabel("Distance in feet").fill("21");
  await quick.getByLabel(/flask ready/).check();
  await expect(submit).toBeDisabled();
  await quick.getByLabel("Distance in feet").fill("20");
  await quick.getByLabel(/flask ready/).check();
  await submit.click();
  const proposal = dm.getByRole("article", {name: "Pending action"});
  await expect(proposal).toContainText("Guard · 20 ft · DC 11 Dexterity");
  await proposal.getByRole("button", {name: "Approve"}).click();
  const save = target.getByRole("region", {name: "Saving throw for Guard"});
  await expect(save).toContainText("DC 11");
  await expect(page.getByRole("region", {name: "Saving throw for Guard"})).toHaveCount(0);
  await save.getByRole("button", {name: "Fail without rolling"}).click();
  const guard = page.locator('[data-roll-drop-sheet-id="player-2"]');
  await expect(guard.locator(".condition-pill").filter({hasText:"Burning"})).toBeVisible();
  await expect(guard).toContainText(/HP 9[6-9]\/100/);
  await page.reload();
  await page.getByRole("button", {name:"Open Rose"}).click();
  await expect(page.getByLabel("Rose character sheet")).toBeVisible();
  await expect(page.locator("summary").filter({hasText: "Throw Alchemist"})).toHaveCount(0);
});
