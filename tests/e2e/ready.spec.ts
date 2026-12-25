import { expect, test } from "@playwright/test";

test("Ready movement, ignore one occurrence and react after another", async ({ page, request }) => {
  const base = "/api/rooms/ready/encounter";
  const start = await request.post(base + "?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  });
  const turnId = (await start.json()).encounter.turnId;
  await page.goto("/ready/player=player-1/sheet");
  const open = page.getByRole("button", { name: "Open Scout" });
  await open.click();
  const panel = page.getByRole("region", { name: "Ready action" });
  await panel.getByText("Ready an action or movement").click();
  await panel.getByLabel("Trigger", { exact: true }).fill("A bell rings");
  await panel.getByRole("combobox", { name: "Response", exact: true }).selectOption("move");
  await panel.getByLabel("I can perceive this trigger.").check();
  await panel.getByRole("button", { name: "Spend action to Ready" }).click();
  await expect(panel).toContainText("A bell rings");
  expect((await request.post(base + "/advance", { params: { playerKey: "dm", turnId } })).ok()).toBeTruthy();
  await page.reload();
  await open.click();
  await panel.getByLabel("This trigger just finished.").check();
  await panel.getByText("Ignore this occurrence").click();
  await expect(panel.getByLabel("This trigger just finished.")).not.toBeChecked();
  await expect(panel).toContainText("Ignored this occurrence");
  const posture = "/api/rooms/ready/sheet/player-1/conditions/prone?playerKey=dm&active=";
  expect((await request.post(posture + "true")).ok()).toBeTruthy();
  await expect(panel).toContainText("Up to 15 ft on ordinary ground or 10 ft in Difficult Terrain");
  await expect(panel.getByLabel("Response speed")).toHaveCount(0);
  expect((await request.post(posture + "false")).ok()).toBeTruthy();
  await panel.getByLabel("Response speed").selectOption("fly");
  await panel.getByLabel("This trigger just finished.").check();
  await panel.getByText("Spend Reaction").click();
  await expect(panel).toContainText("Move up to 50 ft");
  await expect(panel).not.toContainText("A bell rings");
});
