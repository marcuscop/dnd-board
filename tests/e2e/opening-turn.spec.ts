import { expect, test } from "@playwright/test";

test("confirm a second turn, break a tie, reload and return to ordinary order", async ({ page, context }) => {
  const player = await context.newPage();
  await player.goto("/opening-turn/player=player-1/sheet");
  await page.goto("/opening-turn/player=dm/sheet");
  await page.getByRole("button", { name: "Encounter", exact: true }).click();
  const setup = page.getByRole("dialog", { name: "Encounter setup" });
  for (const name of ["Rose", "Guard"]) {
    await setup.locator(".encounter-participant-picker").getByRole("checkbox", { name, exact: true }).check();
  }
  await setup.getByLabel("player-1 initiative").fill("9");
  await setup.getByLabel("player-2 initiative").fill("-1");
  const second = setup.getByRole("checkbox", { name: /Rose.*Thief’s Reflexes.*Second turn at -1/ });
  await expect(second).not.toBeChecked();
  await second.check();
  await setup.getByRole("button", { name: "Move up", exact: true }).click();
  await setup.getByRole("button", { name: "Start", exact: true }).click();
  const turn = page.getByRole("button", { name: "End Turn", exact: true });
  const queue = page.locator(".encounter-queue li");
  const current = page.locator(".encounter-queue li.current");
  await expect(queue).toHaveCount(3);
  await expect(queue.nth(1)).toContainText("2nd turn");
  await expect(current).toHaveText("Rose");
  await expect(player.locator(".encounter-queue li.current")).toHaveText("Rose");
  await player.getByRole("button", { name: "End Turn", exact: true }).click();
  await expect(current).toContainText("2nd turn");
  await page.reload();
  await expect(current).toContainText("2nd turn");
  await turn.click();
  await expect(current).toHaveText("Guard");
  await turn.click();
  await expect(queue).toHaveCount(2);
  await expect(current).toHaveText("Rose");
  await expect(page.locator(".encounter-bar")).toContainText("Round 2");
});
