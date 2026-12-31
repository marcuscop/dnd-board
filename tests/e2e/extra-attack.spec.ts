import { expect, test } from "@playwright/test";

test("Quick Search and sheet show the same paid attack after reload", async ({page, request}) => {
  const base = "/api/rooms/extra-attack";
  const start = await request.post(base + "/encounter?playerKey=dm", { data: [
    { participantId: "player-1", initiative: 20 }, { participantId: "player-2", initiative: 10 }
  ] });
  const { turnId } = (await start.json()).encounter;
  const strike = () => request.post(base + "/sheet/player-1/rolls/attack", {
    params: { playerKey: "player-1", attackId: "unarmedStrike", targets: '["player-2"]', turnId }
  });
  expect((await strike()).ok()).toBeTruthy();
  await page.goto("/extra-attack/player=player-1/sheet");
  await page.getByLabel("Search actions for Scout").fill("unarmed");
  await expect(page.getByRole("dialog", {name:"Quick action for Scout"})).toContainText("1 attack remaining");
  await page.reload();
  await page.getByRole("button", {name:"Open Scout"}).click();
  const charges = page.getByRole("region", {name:"Remaining uses"});
  await expect(charges).toContainText("1 attack remaining");
  expect((await strike()).ok()).toBeTruthy();
  await expect(charges).not.toContainText("attack remaining");
  expect((await strike()).status()).toBe(409);
});
