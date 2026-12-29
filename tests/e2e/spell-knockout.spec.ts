import { expect, test } from "@playwright/test";

test("choose the melee victim of a Self spell inline before DM approval", async ({ page, request }) => {
  const base = "/api/rooms/spell-knockout";
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=adjudication")).ok()).toBeTruthy();
  await page.goto("/spell-knockout/player=player-1/sheet");
  const name = "Quick action for Merlin";
  await page.getByRole("searchbox", { name: "Search actions for Merlin" }).click();
  const dialog = page.getByRole("dialog", { name });
  await dialog.getByLabel("Find an action").fill("vampiric touch");
  await dialog.getByRole("option", { name: /Vampiric Touch/ }).click();
  await expect(dialog).toContainText("Melee spell attack");
  await expect(dialog).toContainText("within reach");
  await dialog.getByRole("button", { name: /Grunt 1/ }).click();
  await dialog.getByRole("button", { name: /Grunt 2/ }).click();
  const sent = page.waitForResponse(r => r.url().includes("/vampiricTouch/rolls/damage"));
  await dialog.getByRole("button", { name: "Send to DM" }).click();
  const response = await sent;
  expect(response.ok()).toBeTruthy();
  const { proposal } = await response.json();
  expect(proposal.targets).toEqual(["player-3"]);
  expect(proposal.mode).toBe("single");
  await expect(dialog).toHaveCount(0);
  await expect(page.getByRole("article", { name: "Pending action" })).toContainText("Vampiric Touch");
});
