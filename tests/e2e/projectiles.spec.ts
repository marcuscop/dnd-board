import { expect, test } from "@playwright/test";

test("quick bar assigns every readied dart before release", async ({ page, request }) => {
  const base = "/api/rooms/projectiles";
  const started = await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2, 3].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  });
  const turnId = (await started.json()).encounter.turnId;
  await page.goto("/projectiles/player=player-1/sheet");
  const dialog = page.getByRole("dialog", { name: "Quick action for Merlin" });
  async function open(label: string) {
    await page.getByRole("button", { name: "Quick action for Merlin" }).click();
    const search = dialog.getByLabel("Find an action");
    await search.fill(label);
    await search.press("Enter");
  }
  await open("Ready Magic Missile");
  await dialog.getByLabel("Casting cost").selectOption("2");
  await dialog.getByLabel("Spell trigger").fill("A bell rings");
  await dialog.getByLabel(/I can perceive/).check();
  await dialog.getByRole("button", { name: "Cast and hold Magic Missile" }).click();
  await expect(dialog).not.toBeVisible();
  expect((await request.post(base + "/encounter/advance", { params: { playerKey: "dm", turnId } })).ok()).toBeTruthy();
  await page.reload();
  await open("Release Magic Missile");
  const release = dialog.getByRole("button", { name: /Release Magic Missile/ });
  await dialog.getByLabel("Dart 1").selectOption("player-2");
  await expect(release).toBeDisabled();
  await dialog.getByText("All darts to first target").click();
  await dialog.getByLabel(/The trigger just finished/).check();
  await dialog.getByLabel("Dart 4").selectOption("player-3");
  await expect(release).toBeDisabled();
  await dialog.getByLabel(/The trigger just finished/).check();
  await release.click();
  await expect(dialog).not.toBeVisible();
  const state = await (await request.get(base + "/sheet?playerKey=dm")).json();
  expect(state.sheets[1].hp.current).toBeLessThanOrEqual(94);
  expect(state.sheets[2].hp.current).toBeLessThanOrEqual(98);
  expect(state.sheets[0].heldSpell).toBeFalsy();
});
