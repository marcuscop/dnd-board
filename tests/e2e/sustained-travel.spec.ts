import { expect, test } from "@playwright/test";

test("travelers see the group Speed and the DM records the rounded stretch", async ({ page, context }) => {
  const player = await context.newPage();
  await player.goto("/sustained-travel/player=player-1/sheet");
  await page.goto("/sustained-travel/player=dm/sheet");
  const settings = async (view: typeof page) => {
    await view.getByRole("button", {name: "Settings", exact: true}).click();
    await view.locator("summary").filter({hasText: "Overland travel"}).click();
    return view.locator(".journey-settings");
  };
  const form = await settings(page);
  await form.getByRole("combobox", {name: "Terrain"}).selectOption("Mountain");
  await form.getByRole("combobox", {name: "Pace"}).selectOption("Fast");
  await form.getByLabel("Everyone flies").check();
  await form.getByLabel("Everyone can sustain").check();
  await expect(form.getByLabel("Double mounted distance")).toHaveCount(0);
  await form.getByLabel("Sustained Speed (ft)").fill("80");
  await form.getByLabel("Available travel minutes").fill("180");
  await form.getByRole("button", {name: "Start travel"}).click();
  await expect(player.locator(".rest-progress")).toHaveText("Travel · Fast · Mountain");
  const readOnly = await settings(player);
  await expect(readOnly).toContainText("Sustained Speed 80 ft · 8 mph at Normal pace");
  await expect(readOnly.getByRole("button", {name: "Finish travel"})).toHaveCount(0);
  await expect(form.getByLabel("Duration")).toHaveAttribute("max", "3");
  await form.getByLabel("Duration").fill("3");
  await expect(form.getByText("32 mi · 180 min", {exact: true})).toBeVisible();
  await form.getByRole("button", {name: "Finish travel"}).click();
  await expect(form.getByRole("status")).toContainText("32 mi · 180 min");
  await expect(player.locator(".rest-progress")).toHaveCount(0);
  await expect(form.getByLabel("Double mounted distance")).toBeEnabled();
});
