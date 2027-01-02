import { expect, test } from "@playwright/test";

test("wear a ring, start a continuous fall and remove the ring aloft after reload", async ({page}) => {
  await page.goto("/continuous-descent/player=player-1/sheet");
  const open = page.getByRole("button", {name:"Open Scout"});
  await open.click();
  const ring = page.locator(".equipment-row").filter({hasText:"Ring of Feather Falling"});
  await ring.locator("select").selectOption("finger");
  const summary = page.locator("summary").filter({hasText:"Resolve fall"});
  await expect(summary).toContainText("while worn");
  await page.getByRole("button", {name:"Back to sheets"}).click();
  await page.getByLabel("Search actions for Scout").fill("ring of feather");
  const quick = page.getByRole("dialog", {name:"Quick action for Scout"});
  await quick.getByRole("option", {name:/Protected descent/}).click();
  await quick.getByLabel("Cause").selectOption("other");
  await quick.getByLabel("Distance to landing").fill("680");
  await expect(quick).toContainText("while worn and attuned");
  await expect(quick).not.toContainText("expires before landing");
  await quick.getByRole("button", {name:"Begin descent"}).click();
  await expect(quick).toHaveCount(0);
  await page.reload();
  await open.click();
  await expect(summary).toContainText("620 ft remaining");
  await ring.locator("select").selectOption("carried");
  await expect(summary).toContainText("Impact pending");
  await summary.click();
  await expect(page.getByLabel("Feet fallen")).toHaveValue("680");
});
