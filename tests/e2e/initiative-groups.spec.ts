import { expect, test } from "@playwright/test";

test("DM creates matching NPCs and rolls a group without combining turns", async ({ page }, info) => {
  const room = `/guards-${info.repeatEachIndex}-${info.retry}`;
  await page.goto(`${room}/player=dm`);
  const name = page.getByLabel("NPC name");
  const add = page.getByRole("button", { name: "Add NPC", exact: true });
  await name.fill("Oak");
  await add.click();
  const source = page.getByRole("combobox", { name: "Base stats" });
  const option = source.locator("option").filter({ hasText: "Copy Oak" });
  await expect(option).toHaveCount(1);
  await source.selectOption((await option.getAttribute("value"))!);
  await name.fill("Ash");
  await add.click();
  await expect(page.getByText("Ash", { exact: true })).toBeVisible();
  await page.goto(`${room}/player=dm/sheet`);
  const npcs = page.locator(".sheet-sections > section").filter({has: page.getByRole("heading", {name: "NPCs"})});
  await expect(npcs).toHaveCSS("border-top-style", "solid");
  await page.getByRole("button", { name: "Encounter", exact: true }).click();
  const setup = page.getByRole("dialog", { name: "Encounter setup" });
  const picker = setup.locator(".encounter-participant-picker");
  for (const box of await picker.getByRole("checkbox").all()) await box.uncheck();
  for (const npc of ["Oak", "Ash"]) await picker.getByRole("checkbox", { name: npc, exact: true }).check();
  for (const npc of ["Oak", "Ash"]) await setup.getByLabel("Initiative group for " + npc).selectOption("1");
  const surprise = setup.getByLabel("Surprised — Ash");
  await surprise.check();
  const roll = setup.getByRole("button", { name: "Roll Initiative" });
  await roll.click();
  await expect(setup.getByRole("alert")).toContainText("Split the group");
  await surprise.uncheck();
  const response = page.waitForResponse(r => r.url().includes("/encounter/initiative?") && r.ok());
  await roll.click();
  const expected = (await (await response).json()).initiatives[0].total;
  const totals = setup.getByRole("spinbutton");
  await expect(totals.first()).toHaveValue(String(expected));
  await expect(totals.last()).toHaveValue(await totals.first().inputValue());
  await expect(setup).toContainText("DM decides · " + expected + " · Oak, Ash");
  await setup.getByRole("button", { name: "Start", exact: true }).click();
  await expect(page.locator(".encounter-queue li")).toHaveText(["Oak", "Ash"]);
  const active = npcs.locator('.sheet-card[aria-current="step"] .text-button');
  await expect(active).toHaveText("Oak");
  await expect(page.locator(".encounter-queue .current")).toHaveText("Oak");
  await page.getByRole("button", { name: "End Turn", exact: true }).click();
  await expect(page.locator(".encounter-queue .current")).toHaveText("Ash");
  await expect(active).toHaveText("Ash");
});

test("same-name NPCs have distinct group selectors", async ({ page, request }, info) => {
  const id = `/guards-twins-${info.repeatEachIndex}-${info.retry}`;
  const create = "/api/rooms" + id + "/npcs?playerKey=dm";
  const first = await (await request.post(create, { data: { name: "Guard" } })).json();
  const second = await (await request.post(create, { data: { name: "Guard", copyStatsFrom: first.id } })).json();
  await page.goto(`${id}/player=dm/sheet`);
  await page.getByRole("button", { name: "Encounter", exact: true }).click();
  const setup = page.getByRole("dialog", { name: "Encounter setup" });
  for (const guard of [first, second]) {
    await setup.getByRole("checkbox", { name: `Guard (${guard.id})`, exact: true }).check();
  }
  for (const guard of [first, second]) {
    await expect(setup.getByLabel(`Initiative group for Guard (${guard.id})`)).toBeVisible();
  }
  await setup.getByRole("button", { name: "Start", exact: true }).click();
  for (const guard of [first, second]) {
    await expect(page.locator(".encounter-queue")).toContainText(`Guard (${guard.id})`);
  }
});
