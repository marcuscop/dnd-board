import { expect, test } from "@playwright/test";

test("travel stops for the affected traveler and the owner resolves the save after reload", async ({ page, context }) => {
  const player = await context.newPage();
  await player.goto("/march/player=player-1/sheet");
  await page.goto("/march/player=dm/sheet");
  await page.getByRole("button", { name: "Settings" }).click();
  await page.locator("summary").filter({ hasText: "Overland travel" }).click();
  const form = page.locator(".journey-settings");
  const start = form.getByRole("button", { name: "Start travel" });
  const finish = form.getByRole("button", { name: "Finish travel" });
  for (const count of ["4", "30"]) {
    await form.getByLabel("Elevation").fill("10000");
    await form.getByLabel("Guard acclimated").check();
    await start.click();
    await expect(form.getByLabel("Travel unit")).toHaveValue(count === "4" ? "hour" : "minute");
    await form.getByLabel("Duration").fill(count);
    await finish.click();
  }
  await expect(page.getByText("Constitution save · DC 11")).toBeVisible();
  await player.reload();
  await expect(player.getByText("Rose · Extended travel")).toBeVisible();
  await player.getByRole("button", { name: "Resolve travel save" }).click();
  await expect(page.getByText("Constitution save · DC 11")).toBeHidden();
  await expect(form.getByText(/Counted travel today/)).toContainText("Rose 9 h · Guard 4 h 30 min");
  await form.getByRole("button", { name: "New travel day" }).click();
  await form.getByRole("button", { name: "Confirm new day" }).click();
  await expect(form.getByText(/Counted travel today/)).toHaveCount(0);
});
