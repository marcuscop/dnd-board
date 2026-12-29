import { expect, test } from "@playwright/test";

test("choose the patient inline and review first aid before spending the action", async ({ page, request, browser }) => {
  const base = "/api/rooms/first-aid-action";
  expect((await request.post(base + "/sheet/player-2/hp?playerKey=dm", { data: { current: 0 } })).ok()).toBeTruthy();
  expect((await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  })).ok()).toBeTruthy();
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=adjudication")).ok()).toBeTruthy();
  await page.goto("/first-aid-action/player=dm/sheet");
  const player = await browser.newPage();
  // Delay the encounter so HTTP sheet data cannot submit an unstamped proposal.
  let releaseRoom!: () => void;
  const ready = new Promise<void>(resolve => { releaseRoom = resolve; });
  await player.routeWebSocket("**/ws", socket => {
    const server = socket.connectToServer();
    server.onMessage(async message => {
      await ready;
      socket.send(message);
    });
  });
  await player.goto("/first-aid-action/player=player-1/sheet");
  const name = "Quick action for Scout";
  const quick = player.getByRole("searchbox", { name: "Search actions for Scout" });
  await quick.click();
  const dialog = player.getByRole("dialog", { name });
  await dialog.getByLabel("Find an action").fill("stabilize");
  await dialog.getByRole("option", { name: /First aid/ }).click();
  await expect(dialog).toContainText("No training or kit required");
  const patient = dialog.getByRole("combobox", { name: "Patient" });
  await expect(patient).toBeDisabled();
  releaseRoom();
  await expect(patient).toBeEnabled();
  await expect(patient.locator("option")).toHaveCount(2);
  await patient.selectOption("player-2");
  await dialog.getByLabel(/reach this patient/).check();
  await dialog.getByRole("button", { name: "Send to DM" }).click();
  const proposal = page.getByRole("article", { name: "Pending action" });
  await expect(proposal).toContainText("First aid · Marina · DC 10 Wisdom (Medicine)");
  await player.getByRole("button", { name: "Open Scout" }).click();
  await expect(player.locator(".encounter-turn-notice")).toContainText("Action 1/1");
  await proposal.getByRole("button", { name: "Approve" }).click();
  await expect(proposal).toHaveCount(0);
  await expect(player.locator(".encounter-turn-notice")).toContainText("Action 0/1");
  const aid = player.getByRole("region", { name: "First aid" });
  await aid.locator("summary").click();
  await expect(aid.getByRole("combobox")).toBeDisabled();
  await player.close();
});
