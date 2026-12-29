import { expect, test } from "@playwright/test";

test("ready a touch attack and choose the creature inline on release", async ({ page, request }) => {
  const base = "/api/rooms/timed-hits";
  const started = await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2, 3].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  });
  const turnId = (await started.json()).encounter.turnId;
  await page.goto("/timed-hits/player=player-1/sheet");
  const dialog = page.getByRole("dialog", { name: "Quick action for Merlin" });
  async function select(action: string) {
    await page.getByRole("searchbox", { name: "Search actions for Merlin" }).click();
    await dialog.getByLabel("Find an action").fill(action);
    await dialog.getByRole("option", { name: new RegExp(action) }).click();
  }
  await select("Ready Shocking Grasp");
  await dialog.getByLabel("Spell trigger").fill("The bell rings");
  await dialog.getByLabel(/I can perceive/).check();
  await dialog.getByRole("button", { name: "Cast and hold Shocking Grasp" }).click();
  await expect(dialog).not.toBeVisible();
  expect((await request.post(base + "/encounter/advance", { params: { playerKey: "dm", turnId } })).ok()).toBeTruthy();
  await page.reload();
  await select("Release Shocking Grasp");
  await expect(dialog).toContainText("within reach");
  const release = dialog.getByRole("button", { name: /Release Shocking Grasp/ });
  await dialog.getByLabel("Attack target").selectOption("player-2");
  await dialog.getByLabel(/The trigger just finished/).check();
  await page.locator('[data-roll-drop-sheet-id="player-3"] .sheet-portrait').click();
  await expect(dialog.getByLabel("Attack target")).toHaveValue("player-3");
  await expect(release).toBeDisabled();
  await dialog.getByLabel(/The trigger just finished/).check();
  const sent = page.waitForRequest(r => r.url().includes("/release"));
  await release.click();
  expect((await sent).postDataJSON().targets).toEqual(["player-3"]);
  await expect(dialog).not.toBeVisible();
});
