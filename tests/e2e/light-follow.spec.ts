import { expect, test } from "@playwright/test";

test("Light follow-up keeps its Bonus Action route and chosen weapon when targeting", async ({ page, request }) => {
  const base = "/api/rooms/light-follow";
  const encounter = await request.post(base + "/encounter?playerKey=dm", { data: [
    { participantId: "player-1", initiative: 20 }, { participantId: "player-2", initiative: 10 }
  ] });
  const { turnId } = (await encounter.json()).encounter;
  const attack = await request.post(base + "/sheet/player-1/rolls/attack", {
    params: { playerKey: "player-1", attackId: "club", targets: '["player-2"]', turnId }
  });
  expect(attack.ok()).toBeTruthy();
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=approval")).ok()).toBeTruthy();
  await page.goto("/light-follow/player=player-1/sheet");
  await page.getByRole("button", { name: "Open Scout" }).click();
  await page.locator(".ability-roll-actions").getByRole("button", { name: /Dagger/i }).click();
  await page.getByRole("combobox", { name: "Attack option", exact: true }).selectOption("martialStrength");
  await page.reload();
  await page.getByLabel("Search actions for Scout").fill("light weapon");
  const quick = page.getByRole("dialog", { name: "Quick action for Scout" });
  await quick.getByRole("option", { name: /Light Weapon Attack.*Dagger/i }).click();
  await quick.getByLabel("Attack option").selectOption("martialDexterity");
  await page.getByRole("button", { name: "Target Marina" }).click();
  const result = page.waitForResponse(r => r.url().includes("/abilities/lightWeaponAttack/rolls/dagger?"));
  await quick.getByRole("button", { name: "Send to DM" }).click();
  const { proposal } = await (await result).json();
  expect(proposal.label).toContain("Dexterity · Martial Arts 1d6");
  expect(proposal.targets).toEqual(["player-2"]);
});
