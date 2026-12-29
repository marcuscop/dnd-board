import { expect, test } from "@playwright/test";

test("class recovery updates an open player sheet only after rolling", async ({ page, context, request }) => {
  const player = await context.newPage();
  await page.goto("/initiative-pools/player=dm/sheet");
  for (const path of ["player-1/resources/bardicInspiration", "player-2/resources/wildShape"]) {
    expect((await request.post("/api/rooms/initiative-pools/sheet/" + path + "?playerKey=dm&currentUses=0")).ok()).toBeTruthy();
  }
  await player.goto("/initiative-pools/player=player-1/sheet");
  await player.getByRole("button", { name: "Open Rose" }).click();
  const charge = player.locator(".charge").filter({ hasText: "Bardic Inspiration" });
  await expect(charge).toHaveText("Bardic Inspiration 0/3");
  await expect(charge).toHaveAttribute("title", /Initiative · restore to 2/);
  await page.getByRole("button", { name: "Encounter", exact: true }).click();
  const setup = page.getByRole("dialog", { name: "Encounter setup" });
  for (const name of ["Rose", "Guard"]) {
    await setup.locator(".encounter-participant-picker").getByRole("checkbox", { name, exact: true }).check();
  }
  await setup.getByRole("button", { name: "Use Scores" }).click();
  await expect(setup.getByLabel("player-1 initiative")).toHaveValue("10");
  await expect(charge).toHaveText("Bardic Inspiration 0/3");
  await setup.getByRole("button", { name: "Roll Initiative" }).click();
  await expect(setup).toContainText("Rose · Recovered Bardic Inspiration (2/3)");
  await expect(setup).toContainText("Guard · Recovered Wild Shape (1/4)");
  await expect(charge).toHaveText("Bardic Inspiration 2/3");
  await player.locator(".resource-row").filter({ hasText: "Superior Inspiration" })
    .getByRole("button", { name: "-", exact: true }).click();
  await expect(charge).toHaveText("Bardic Inspiration 1/3");
  await player.reload();
  await player.getByRole("button", { name: "Open Rose" }).click();
  await expect(charge).toHaveText("Bardic Inspiration 1/3");
});
