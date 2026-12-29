import { expect, test } from "@playwright/test";

test("approve fuel from the quick bar and operate lights from the sheet", async ({page, context, request}) => {
  const base = "/api/rooms/lighting";
  for (const item of ["hoodedLantern", "lamp", "bullseyeLantern", "oil", "tinderbox"]) {
    expect((await request.post(base + "/sheet/player-1/inventory?playerKey=dm", {
      data: {action: "grant", item}
    })).ok()).toBeTruthy();
  }
  const policy = async (name: string) =>
    expect((await request.post(base + "/action-policy?playerKey=dm&policy=" + name)).ok()).toBeTruthy();
  await policy("approval");
  const dm = await context.newPage();
  await dm.goto("/lighting/player=dm/sheet");
  await page.goto("/lighting/player=player-1/sheet");
  await page.getByLabel("Search actions for Rose").fill("lantern");
  const quick = page.getByRole("dialog", {name: "Quick action for Rose"});
  await quick.getByRole("option", {name: /^Lighting/}).click();
  await expect(quick).toContainText("60 ft bright + 60 ft dim · cone");
  await expect(quick).toContainText("15 ft bright + 30 ft dim · radius");
  const hood = page.getByRole("group", {name: /^Hooded Lantern/});
  await hood.getByLabel(/Confirm access/).check();
  await hood.getByText(/Send to DM · Fill/).click();
  const review = dm.getByRole("article", {name: "Pending action"});
  await expect(review).toContainText("Hooded Lantern · Fill with one Oil flask");
  await review.getByRole("button", {name: "Approve"}).click();
  await expect(review).toHaveCount(0);
  await policy("adjudication");
  await page.reload();
  await page.getByRole("button", {name: "Open Rose"}).click();
  await page.locator("summary").filter({hasText: /^Lighting/}).click();
  await expect(hood).toContainText("06:00:00 left");
  await expect(hood.getByText("Confirm external ignition")).toHaveCount(0);
  await hood.getByLabel(/Confirm access/).check();
  await hood.getByText(/Light with Tinderbox/).click();
  await expect(hood).toContainText("Lit · 06:00:00");
  await hood.getByLabel(/Confirm access/).check();
  await hood.getByText(/Lower hood/).click();
  await expect(hood).toContainText("5 ft dim only");
  await dm.getByRole("button", {name: "Open Rose"}).click();
  await dm.locator("summary").filter({hasText: /^Lighting/}).click();
  const control = dm.getByRole("group", {name: /^Hooded Lantern/});
  await control.getByLabel(/Confirm access/).check();
  await control.getByLabel("Elapsed seconds").fill("61");
  await control.getByText("Apply elapsed time").click();
  await expect(hood).toContainText("05:58:59 left");
  await hood.getByLabel(/Confirm access/).check();
  await hood.getByText(/Extinguish · Utilize/).click();
  await expect(hood).toContainText("Unlit · 05:58:59");
});
