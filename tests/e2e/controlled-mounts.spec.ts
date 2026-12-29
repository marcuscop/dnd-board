import { expect, test } from "@playwright/test";

test("direct a trained mount on the riding turn and refresh only on the next shared turn", async ({ page, request }) => {
  const base = "/api/rooms/controlled";
  const start = await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  });
  expect(start.ok()).toBeTruthy();
  await page.goto("/controlled/player=player-1/sheet");
  const search = page.getByLabel("Search actions for Rose");
  const dialog = page.getByRole("dialog", { name: "Quick action for Rose" });
  await search.fill("mount");
  await dialog.getByRole("option", { name: /^Mount a creature/ }).click();
  await page.getByRole("button", { name: "Target Guard" }).click();
  await dialog.getByLabel(/trained to accept/).check();
  await dialog.getByLabel(/Within 5 ft/).check();
  await dialog.getByRole("button", { name: "Mount", exact: true }).click();
  await expect(dialog).toHaveCount(0);
  await expect(page.locator(".condition-pill").filter({ hasText: /^Riding Guard · controlled$/ })).toBeVisible();
  const queue = page.locator(".encounter-queue li");
  await expect(queue).toHaveCount(1);
  await expect(queue).toContainText("Rose+ Guard");
  async function direct() {
    await search.fill("direct mount");
    await dialog.getByRole("option", { name: /^Direct mount/ }).click();
  }
  await direct();
  await dialog.getByRole("button", { name: "Dash", exact: true }).click();
  await expect(dialog).toHaveCount(0);
  await direct();
  await expect(dialog).toContainText("Guard · Action spent");
  await expect(dialog).toContainText("60 ft left");
  await dialog.getByLabel("Distance in feet").fill("40");
  await dialog.getByRole("button", { name: "Move", exact: true }).click();
  await expect(dialog).toHaveCount(0);
  await page.reload();
  await page.getByRole("button", { name: "Open Rose" }).click();
  await page.locator("summary").filter({ hasText: "Direct Guard" }).click();
  await expect(page.getByText(/40 ft spent · 20 ft left/)).toBeVisible();
  await expect(page.getByRole("region", { name: "Movement", exact: true })).toContainText("15 ft spent");
  const { encounter } = await start.json();
  const next = await request.post(base + "/encounter/advance", { params: { playerKey: "dm", turnId: encounter.turnId } });
  expect((await next.json()).encounter.currentParticipantId).toBe("player-1");
  await page.locator("summary").filter({ hasText: "Direct Guard" }).click();
  const group = page.getByRole("group", { name: "Guard · Action available" });
  await group.getByRole("button", { name: "Dodge" }).click();
  await expect(page.getByText("Guard is Dodging.")).toBeVisible();
});
