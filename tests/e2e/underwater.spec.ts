import { expect, test } from "@playwright/test";

test("DM confirms submersion separately from a character's own defenses", async ({ page, context }) => {
  const dm = await context.newPage();
  await dm.goto("/underwater/player=dm/sheet");
  await page.goto("/underwater/player=player-1/sheet");
  await dm.getByRole("button", { name: "Open Rose" }).click();
  const setting = dm.getByRole("checkbox", { name: "Underwater" });
  const badge = page.locator(".condition-pill").filter({ hasText: "Underwater · Fire resistance" });
  await setting.click();
  await expect(setting).toBeChecked();
  await expect(badge).toBeVisible();
  await page.reload();
  await expect(badge).toBeVisible();
  await page.getByRole("button", { name: "Open Rose" }).click();
  await expect(page.getByRole("checkbox", { name: "Underwater" })).toHaveCount(0);
  await expect(page.getByLabel("Rose character sheet").getByText("Underwater · Fire resistance", { exact: true })).toBeVisible();
  await setting.click();
  await expect(setting).not.toBeChecked();
  await expect(page.getByText("Underwater · Fire resistance", { exact: true })).toHaveCount(0);
});

test("joining catches a missed correction and ignores a delayed older sheet", async ({ page, request }) => {
  const base = "/api/rooms/join-race";
  let releaseJoin!: () => void;
  let releaseGet!: () => void;
  let captured!: () => void;
  const join = new Promise<void>(resolve => { releaseJoin = resolve; });
  const delayed = new Promise<void>(resolve => { releaseGet = resolve; });
  const initial = new Promise<void>(resolve => { captured = resolve; });
  await page.routeWebSocket("**/ws", socket => {
    const server = socket.connectToServer();
    socket.onMessage(async message => { await join; server.send(message); });
  });
  await page.route("**/api/rooms/join-race/sheet?*", async route => {
    const response = await route.fetch();
    captured();
    await delayed;
    await route.fulfill({ response });
  });
  await page.goto("/join-race/player=player-1/sheet");
  await initial;
  expect((await request.post(base + "/sheet/player-1/underwater?playerKey=dm&active=true")).ok()).toBeTruthy();
  releaseJoin();
  const badge = page.locator(".condition-pill").filter({ hasText: "Underwater · Fire resistance" });
  await expect(badge).toBeVisible();
  const response = page.waitForResponse(r => r.url().includes(base + "/sheet?"));
  releaseGet();
  await (await response).finished();
  await page.getByRole("button", { name: "Open Rose" }).click();
  await expect(page.getByLabel("Rose character sheet").getByText("Underwater · Fire resistance")).toBeVisible();
});
