import { expect, test } from "@playwright/test";

test("hold Heroism privately and release after a later trigger", async ({ page, request }) => {
  const base = "/api/rooms/held";
  const start = await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  });
  const turnId = (await start.json()).encounter.turnId;
  const open = async () => {
    await page.goto("/held/player=player-1/sheet");
    await page.getByRole("button", { name: "Open Rose" }).click();
  };
  await open();
  await page.getByLabel(/Casting cost for Heroism/).selectOption({ label: "L2" });
  await page.getByText("Ready Heroism", { exact: true }).click();
  await page.getByLabel("Spell trigger").fill("The gate opens");
  await page.getByLabel(/I can perceive this trigger, speak/).check();
  await page.getByRole("button", { name: "Cast and hold Heroism" }).click();
  const held = page.getByRole("group", { name: "Holding Heroism · Level 2" });
  await expect(held).toContainText("The gate opens");
  await expect(page.getByText("End Heroism", { exact: true })).toHaveCount(0);
  const peer = await request.get(base + "/sheet/player-1?playerKey=player-2");
  expect(peer.ok()).toBeTruthy();
  expect(await peer.text()).not.toContain("The gate opens");
  expect((await request.post(base + "/encounter/advance", { params: { playerKey: "dm", turnId } })).ok()).toBeTruthy();
  await open();
  await held.getByText("Ignore this trigger").click();
  await expect(held).toContainText("Still holding");
  await held.getByLabel("Rose").check();
  await held.getByLabel("Guard").check();
  await held.getByLabel(/The trigger just finished/).check();
  await held.getByRole("button", { name: /Release Heroism/ }).click();
  await expect(held).toHaveCount(0);
  await expect(page.getByText("End Heroism", { exact: true })).toBeVisible();
});
