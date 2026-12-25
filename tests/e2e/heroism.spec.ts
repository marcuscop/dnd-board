import { expect, test } from "@playwright/test";

test("Heroism shares a slot, grants on turn start and lets the recipient replace higher temporary HP", async ({ page, request }) => {
  const base = "/api/rooms/heroism";
  const open = async () => {
    await page.goto("/heroism/player=dm/sheet");
    await page.getByRole("button", { name: "Open Rose" }).click();
  };
  await open();
  await page.getByLabel(/Casting cost for Heroism/).selectOption({ label: "L2" });
  const group = page.getByRole("group", { name: /Choose up to 2 willing/ });
  await group.getByLabel("Rose").check();
  await group.getByLabel("Guard").check();
  await expect(group.getByText("Cast Heroism")).toBeDisabled();
  await group.getByLabel(/I can speak/).check();
  await group.getByText("Cast Heroism").click();
  await expect(page.getByRole("button", { name: "End Heroism" })).toBeVisible();
  const started = await request.post(base + "/encounter?playerKey=dm", {
    data: [{ participantId: "player-2", initiative: 20 }, { participantId: "player-1", initiative: 10 }]
  });
  expect(started.ok()).toBeTruthy();
  const turnId = (await started.json()).encounter.turnId;
  const other = await request.post(base + "/sheet/player-2/protection/cast", {
    params: { playerKey: "player-2", turnId, confirmed: true, castKey: "heroism", spellSlotLevel: 1 },
    data: ["player-2"]
  });
  expect(other.ok()).toBeTruthy();
  await open();
  await page.getByRole("button", { name: "End Heroism" }).click();
  await expect(page.getByRole("button", { name: "End Heroism" })).toHaveCount(0);
  let turn = turnId;
  for (let i = 0; i < 2; i++) {
    const response = await request.post(base + "/encounter/advance", { params: { playerKey: "dm", turnId: turn } });
    expect(response.ok()).toBeTruthy();
    turn = (await response.json()).encounter.turnId;
  }
  const recipient = await page.context().newPage();
  await recipient.goto("/heroism/player=player-2/sheet");
  await expect(recipient.getByText("Keep 3 temporary HP")).toBeVisible();
  await recipient.getByText("Replace with 2 temporary HP").click();
  await expect(recipient.getByText("Keep 3 temporary HP")).toHaveCount(0);
  const result = await request.get(base + "/sheet/player-2?playerKey=player-2");
  expect((await result.json()).sheet.hp.temporary).toBe(2);
});
