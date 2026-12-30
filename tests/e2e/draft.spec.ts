import { expect, test } from "@playwright/test";

test("a mixed team can start at the wagon's exact limit and players see the load", async ({page, context}) => {
  const player = await context.newPage();
  const settings = async (view: typeof page) => {
    await view.getByRole("button", {name:"Settings", exact:true}).click();
    await view.locator("summary").filter({hasText:"Overland travel"}).click();
    return view.locator(".journey-settings");
  };
  await player.goto("/draft-team/player=player-1/sheet");
  await page.goto("/draft-team/player=dm/sheet");
  const form = await settings(page);
  await form.getByLabel("Animal-drawn vehicle").check();
  await expect(form.getByLabel("Double mounted distance")).toHaveCount(0);
  await form.getByLabel("Draft Horse").fill("1");
  await form.getByLabel("Mule").fill("1");
  await expect(form.getByText(/4800 lb pull .* 400 lb vehicle = 4400 lb payload/)).toBeVisible();
  const payload = form.getByLabel("Passengers and cargo");
  await payload.fill("4401");
  await expect(form.getByText("1 lb over capacity")).toBeVisible();
  await form.getByRole("button", {name:"Start travel"}).click();
  await expect(payload).toBeVisible();
  await payload.fill("4400");
  await form.getByRole("button", {name:"Start travel"}).click();
  await expect(player.locator(".rest-progress")).toHaveText("Travel · Normal · Grassland");
  const view = await settings(player);
  await expect(view).toContainText("Wagon · 1 × Draft Horse, 1 × Mule · 4400/4400 lb payload");
  await expect(view.getByRole("button", {name:"Finish travel"})).toHaveCount(0);
  await form.getByRole("button", {name:"Finish travel"}).click();
  await expect(form.getByRole("status")).toContainText("4400/4400 lb payload · 3 mi · 60 min");
  await expect(player.locator(".rest-progress")).toHaveCount(0);
});
