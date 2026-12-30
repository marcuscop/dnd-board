import { expect, test } from "@playwright/test";

test("DM manages shared loads and players see immersion without the hidden ice roll", async ({ page, context }) => {
  const player = await context.newPage();
  await player.goto("/thin-ice/player=player-1/sheet");
  await player.getByRole("button", { name: "Open Rose" }).click();
  await page.goto("/thin-ice/player=dm/sheet");
  const open = async () => {
    await page.getByRole("button", { name: "Settings", exact: true }).click();
    await page.locator("summary").filter({hasText: "Thin Ice"}).click();
  };
  await open();
  const editor = page.locator(".thin-ice");
  await editor.getByLabel("New square").fill("West bank");
  await editor.getByText("Roll tolerance").click();
  await editor.getByRole("checkbox", {name: "Rose"}).check();
  const limit = (await editor.locator("strong").innerText()).split(" ")[2];
  await editor.getByLabel("Rose load (lb)").fill(limit);
  await editor.getByRole("button", {name: /Apply load/}).click();
  await expect(editor.locator("strong")).toHaveText(limit + " / " + limit + " lb · holding");
  await page.reload();
  await open();
  await expect(editor.getByLabel("Rose load (lb)")).toHaveValue(limit);
  await editor.getByLabel("Other weight (lb)").fill("0.5");
  await editor.getByRole("button", {name: /Apply load/}).click();
  await expect(editor.locator("strong")).toContainText("broken");
  await expect(player.getByText("Frigid water · 0 min", {exact:true})).toBeVisible();
  await expect(player.getByText(/West bank/)).toHaveCount(0);
  await page.getByRole("button", {name: "Close settings"}).click();
  await page.getByRole("button", {name: "Open Rose"}).click();
  await page.locator("summary").filter({hasText:"Water exposure"}).click();
  await expect(page.getByRole("combobox", {name:"Exposure", exact:true})).toHaveValue("frigid");
  await page.getByRole("button", {name:"End exposure", exact:true}).click();
  await expect(player.getByText(/Frigid water ·/)).toHaveCount(0);
});
