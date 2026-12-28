import { expect, test } from "@playwright/test";

test("review placement and track ground Oil through re-entry", async ({page, context, request}) => {
  const base = "/api/rooms/ground-oil";
  expect((await request.post(base + "/sheet/player-1/inventory?playerKey=dm", {
    data: {action: "grant", item: "oil"}
  })).ok()).toBeTruthy();
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=adjudication")).ok()).toBeTruthy();
  const dm = await context.newPage();
  await dm.goto("/ground-oil/player=dm/sheet");
  await page.goto("/ground-oil/player=player-1/sheet");
  await page.getByLabel("Search actions for Rose").fill("pour");
  const quick = page.getByRole("dialog", {name: "Quick action for Rose"});
  await quick.getByRole("option", {name: /^Pour Oil/}).click();
  await quick.getByLabel("Public location").fill("East gate");
  await quick.getByLabel("Distance in feet").fill("6");
  await quick.getByLabel(/level ground within/).check();
  const submit = quick.getByRole("button", {name: "Send to DM"});
  await expect(submit).toBeDisabled();
  await quick.getByLabel("Distance in feet").fill("5");
  await quick.getByLabel(/level ground within/).check();
  await submit.click();
  const review = dm.getByRole("article", {name: "Pending action"});
  await expect(review).toContainText("East gate · 5-foot square · 5 ft · Utilize");
  await review.getByRole("button", {name: "Approve"}).click();
  await dm.getByRole("button", {name: "Open Guard"}).click();
  const summary = dm.locator("summary").filter({hasText: /^Ground Oil/});
  await summary.click();
  await dm.getByText("Confirm Oil ignition").click();
  const guard = page.locator('[data-roll-drop-sheet-id="player-2"]');
  await expect(guard).toContainText("HP 100/100");
  await dm.getByText("Guard enters", {exact:true}).click();
  await expect(guard).toContainText("HP 95/100");
  await page.reload();
  await expect(guard).toContainText("Oil · East gate · Lit");
  await dm.getByText("Guard leaves", {exact:true}).click();
  await dm.getByText("Guard enters", {exact:true}).click();
  await expect(dm.getByText("Guard leaves", {exact:true})).toBeVisible();
  await expect(guard).toContainText("HP 95/100");
  await page.getByRole("button", {name: "Open Rose"}).click();
  await page.locator("summary").filter({hasText: /^Ground Oil/}).click();
  await expect(page.getByText("Remove patch")).toHaveCount(0);
});
