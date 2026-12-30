import { expect, test } from "@playwright/test";

test("the DM grants a chime and the player spends a charge to cast Knock", async ({ page, request }) => {
  await page.goto("/chime/player=dm/sheet");
  await page.getByRole("button", { name: "Open Scout" }).click();
  await page.getByText("DM · Grant equipment").click();
  await page.getByLabel("Equipment to grant").selectOption("chimeOfOpening");
  await page.getByRole("button", { name: "Grant item" }).click();
  await expect(page.locator(".inventory strong")).toContainText("10 uses");

  const start = await request.post("/api/rooms/chime/encounter?playerKey=dm", {
    data: [{ participantId: "player-1", initiative: 16 }]
  });
  expect(start.ok()).toBeTruthy();
  await page.goto("/chime/player=player-1/sheet");
  await page.getByRole("button", { name: "Open Scout" }).click();
  await expect(page.locator(".encounter-turn-notice")).toContainText("Current turn · Action 1/1");
  const bag = page.locator(".inventory");
  await expect(bag).toContainText("Arcane Lock for 10 minutes");
  await bag.getByLabel("Visible object within 60 feet").fill("Vault door");
  await bag.getByRole("button", { name: "Cast Knock (Magic action)" }).click();
  await expect(bag.locator("output")).toContainText("Knock on Vault door");
  await expect(bag.locator("strong")).toContainText("9 uses");
  await expect(page.locator(".encounter-turn-notice")).toContainText("Action 0/1");
});

test("a Thief chooses a patient by card and spends Fast Hands before using the ordinary action", async ({ page, context, request }) => {
  const base = "/api/rooms/fast-items";
  const bag = base + "/sheet/player-1/inventory?playerKey=dm";
  for (const item of ["healersKit", "chimeOfOpening"]) {
    expect((await request.post(bag, { data: { action: "grant", item } })).ok()).toBeTruthy();
  }
  expect((await request.post(base + "/sheet/player-2/hp?playerKey=dm", { data: { current: 0 } })).ok()).toBeTruthy();
  expect((await request.post(base + "/encounter?playerKey=dm", {
    data: [{ participantId: "player-1", initiative: 16 }, { participantId: "player-2", initiative: 9 }]
  })).ok()).toBeTruthy();
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=adjudication")).ok()).toBeTruthy();
  const dm = await context.newPage();
  await dm.goto("/fast-items/player=dm/sheet");
  const review = dm.getByRole("article", { name: "Pending action" });
  // The HTTP sheet can arrive before the socket supplies the turn ID.
  let releaseRoom!: () => void;
  const ready = new Promise<void>(resolve => { releaseRoom = resolve; });
  await page.routeWebSocket("**/ws", socket => {
    const server = socket.connectToServer();
    server.onMessage(async message => {
      await ready;
      socket.send(message);
    });
  });
  await page.goto("/fast-items/player=player-1/sheet");
  const search = page.getByLabel("Search actions for Rose");
  const dialog = page.getByRole("dialog", { name: "Quick action for Rose" });
  await search.fill("healers kit");
  await dialog.getByRole("option").first().click();
  const confirm = dialog.getByRole("button", { name: "Send to DM", exact: true });
  await expect(confirm).toBeDisabled();
  const guard = page.getByRole("button", { name: "Target Guard" });
  await expect(dialog.getByLabel("Find a target")).toBeDisabled();
  await expect(guard).toHaveCount(0);
  releaseRoom();
  await guard.click();
  await expect(guard).toHaveAttribute("aria-pressed", "true");
  await dialog.getByLabel(/Fast Hands/).check();
  await confirm.click();
  await expect(dialog).toBeHidden();
  await expect(review).toContainText("Guard");
  await expect(review).toContainText("Fast Hands");
  await review.getByRole("button", { name: "Approve" }).click();
  await expect(review).toBeHidden();
  await search.fill("chime");
  await dialog.getByRole("option").first().click();
  await dialog.getByLabel("Visible object within 60 feet").fill("Iron gate");
  await dialog.getByRole("button", { name: "Send to DM" }).click();
  await expect(dialog).toBeHidden();
  await expect(review).toContainText("Iron gate");
  await expect(review).toContainText("Magic action");
  await review.getByRole("button", { name: "Approve" }).click();
  await expect(review).toBeHidden();
  await page.reload();
  await page.getByRole("button", { name: "Open Rose" }).click();
  await expect(page.locator(".inventory strong").filter({ hasText: "9 uses" })).toHaveCount(2);
});
