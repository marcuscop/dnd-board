import { expect, test } from "@playwright/test";

test("the owner sees the pending Concentration total before Burning changes HP", async ({page, request, context}) => {
  const campaign = "/concentration-inspiration";
  const base = "/api/rooms" + campaign;
  const actor = base + "/sheet/player-1";
  expect((await request.post(actor + "/mark/cast?playerKey=player-1&targetSheetId=player-2&castKey=hunterSMark")).ok()).toBeTruthy();
  expect((await request.post(actor + "/inspiration-award?playerKey=dm")).ok()).toBeTruthy();
  expect((await request.post(actor + "/burning?playerKey=dm&active=true")).ok()).toBeTruthy();
  const other = await context.newPage();
  await other.goto(campaign + "/player=player-2/sheet");
  await page.goto(campaign + "/player=player-1/sheet");
  const card = page.locator('[data-roll-drop-sheet-id="player-1"]');
  await expect(card).toContainText("HP 40/40");
  expect((await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({participantId: "player-" + i, initiative: 20 - i}))
  })).ok()).toBeTruthy();
  const panel = page.getByRole("region", {name: "Heroic Inspiration for Rose"});
  await expect(panel).toContainText(/Concentration Save · \d+ vs DC 10/);
  await expect(other.getByRole("region", {name: "Heroic Inspiration for Rose"})).toHaveCount(0);
  const reroll = panel.getByRole("button", {name: /Reroll .*d20 rolled/});
  const die = await reroll.innerText();
  await page.reload();
  await expect(reroll).toHaveText(die);
  await expect(card).toContainText("HP 40/40");
  await reroll.click();
  await expect(panel).toHaveCount(0);
  await expect(card).toContainText(/HP 3[6-9]\/40/);
  await expect(other.locator('[data-roll-drop-sheet-id="player-1"]')).toContainText(/HP 3[6-9]\/40/);
});
