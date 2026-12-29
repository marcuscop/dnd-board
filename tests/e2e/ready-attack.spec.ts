import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

async function start(request: APIRequestContext, base: string) {
  const response = await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  });
  expect(response.ok()).toBeTruthy();
  return (await response.json()).encounter.turnId;
}

async function quick(page: Page, name: string) {
  const button = "Quick action for Scout";
  await page.getByRole("searchbox", { name: "Search actions for Scout" }).click();
  const dialog = page.getByRole("dialog", { name: button });
  await dialog.getByLabel("Find an action").fill(name);
  await expect(dialog.getByRole("option", { name: new RegExp(name) })).toHaveAttribute("aria-selected", "true");
  await dialog.getByLabel("Find an action").press("Enter");
  await expect(dialog.getByRole("heading", { name })).toBeVisible();
  return dialog;
}

test("approve Ready Attack once, then choose the strike and target on the next turn", async ({ page, request, browser }) => {
  const base = "/api/rooms/ready-attack";
  const turnId = await start(request, base);
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=approval")).ok()).toBeTruthy();
  await page.goto("/ready-attack/player=dm/sheet");
  const player = await browser.newPage();
  await player.goto("/ready-attack/player=player-1/sheet");
  const declare = await quick(player, "Ready Attack");
  await expect(declare.getByRole("combobox", { name: "Target", exact: true })).toHaveCount(0);
  await declare.getByLabel("Trigger", { exact: true }).fill("The bell rings");
  await declare.getByLabel("I can perceive this trigger.").check();
  await declare.getByRole("button", { name: "Send to DM" }).click();
  const proposal = page.getByRole("article", { name: "Pending action" });
  await expect(proposal).toContainText(/attack/i);
  await expect(proposal).toContainText("The bell rings");
  await proposal.getByRole("button", { name: "Approve" }).click();
  await expect(proposal).toHaveCount(0);
  expect((await request.post(base + "/encounter/advance", { params: { playerKey: "dm", turnId } })).ok()).toBeTruthy();
  await player.reload();
  const respond = await quick(player, "Use readied Attack");
  await expect(respond).toContainText("The bell rings");
  const target = respond.getByRole("combobox", { name: "Target", exact: true });
  await expect(target.locator("option")).toHaveCount(2);
  await player.locator('[data-roll-drop-sheet-id="player-2"] .sheet-portrait').click();
  await expect(target).toHaveValue("player-2");
  const attack = respond.getByRole("combobox", { name: "Attack", exact: true });
  await attack.selectOption("grapple");
  await expect(respond.getByLabel("Target is at most one size larger.")).toBeVisible();
  await respond.getByRole("button", { name: "Ignore this occurrence" }).click();
  await expect(target).toHaveValue("");
  await target.selectOption("player-2");
  await attack.selectOption("attack-unarmedStrike");
  await expect(respond).toContainText("One attack off turn");
  await expect(respond).toContainText("Check cover, charm, ammunition and equipment");
  await respond.getByLabel("Target is eligible").check();
  await respond.getByLabel("This trigger just finished.").check();
  const result = player.waitForResponse(r => new URL(r.url()).pathname.endsWith("/ready"));
  await respond.getByRole("button", { name: "Spend Reaction and attack" }).click();
  expect((await result).ok()).toBeTruthy();
  await expect(respond).not.toBeVisible();
  await expect(proposal).toHaveCount(0);
  await player.getByRole("button", { name: "Open Scout" }).click();
  await expect(player.locator(".encounter-turn-notice")).toContainText("Reactions 0/1");
  await expect(player.getByText("Attack when The bell rings", { exact: false })).toHaveCount(0);
  await player.close();
});

test("a readied attack against Dodge requires the DM's sight decision on the sheet", async ({ page, request }) => {
  const base = "/api/rooms/ready-dodge";
  const turnId = await start(request, base);
  await page.goto("/ready-dodge/player=player-1/sheet");
  const open = page.getByRole("button", { name: "Open Scout" });
  await open.click();
  const region = page.getByRole("region", { name: "Ready action" });
  await region.getByText("Ready an action or movement").click();
  await region.getByLabel("Trigger", { exact: true }).fill("Marina dodges");
  await region.getByRole("combobox", { name: "Response", exact: true }).selectOption("attack");
  await region.getByLabel("I can perceive this trigger.").check();
  await region.getByRole("button", { name: "Spend action to Ready" }).click();
  await expect(region).toContainText("Attack when Marina dodges");
  const next = await request.post(base + "/encounter/advance", { params: { playerKey: "dm", turnId } });
  expect((await request.post(base + "/sheet/player-2/dodge", {
    params: { playerKey: "dm", turnId: (await next.json()).encounter.turnId }
  })).ok()).toBeTruthy();
  await page.reload();
  await open.click();
  async function choose() {
    await region.getByRole("combobox", { name: "Target", exact: true }).selectOption("player-2");
    await region.getByRole("combobox", { name: "Attack", exact: true }).selectOption("attack-unarmedStrike");
  }
  await choose();
  await expect(region).toContainText("Ask the DM");
  await expect(region.getByRole("button", { name: "Spend Reaction and attack" })).toHaveCount(0);
  await page.goto("/ready-dodge/player=dm/sheet");
  await open.click();
  await choose();
  await region.getByLabel("Can Marina see the attacker?").selectOption("yes");
  await region.getByLabel("Target is eligible").check();
  await region.getByLabel("This trigger just finished.").check();
  const result = page.waitForResponse(r => new URL(r.url()).pathname.endsWith("/ready"));
  await region.getByRole("button", { name: "Spend Reaction and attack" }).click();
  const resolved = (await (await result).json()).resolution;
  expect(resolved.targetSheetId).toBe("player-2");
  expect(resolved.roll.attackKind).toBe("readied");
  expect(resolved.roll.d20Disadvantage).toBeTruthy();
});
