import { expect, test } from "@playwright/test";

test("the DM can pass or resolve one Reaction against the mover before departure", async ({ page, request }) => {
  const base = "/api/rooms/opportunity";
  const response = await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  });
  expect(response.ok()).toBeTruthy();
  await page.goto("/opportunity/player=dm/sheet");
  await page.getByRole("button", { name: "Open Scout" }).click();
  const region = page.getByRole("region", { name: "Movement", exact: true });
  await region.getByText("Check Opportunity Attack").click();
  await region.getByLabel("Movement source").selectOption("own");
  await region.getByLabel("Leaving reach?").selectOption("true");
  await region.getByLabel("Attacker sees mover?").selectOption("true");
  const check = region.getByRole("button", { name: "Check departure" });
  await check.click();
  await region.getByRole("button", { name: "Pass without spending" }).click();
  await check.click();
  await region.getByLabel("Reactor").selectOption("player-2");
  await region.getByRole("combobox", { name: "Attack", exact: true }).selectOption("attack-unarmedStrike");
  await region.getByLabel(/Marina chooses to react/).check();
  const result = page.waitForResponse(r => new URL(r.url()).pathname.endsWith("/opportunity"));
  await region.getByRole("button", { name: "Spend Reaction and attack" }).click();
  const resolved = (await (await result).json()).resolution;
  expect(resolved.targetSheetId).toBe("player-1");
  expect(resolved.roll.attackKind).toBe("opportunity");
  await page.reload();
  await page.getByRole("button", { name: "Open Marina" }).click();
  await expect(page.locator(".encounter-turn-notice")).toContainText("Reactions 0/1");
});
