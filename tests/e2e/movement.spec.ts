import { expect, test } from "@playwright/test";

test("a rogue can Dash and Disengage, with DM rulings before and after", async ({ page, request }) => {
  const base = "/api/rooms/movement";
  const started = await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  });
  const turnId = (await started.json()).encounter.turnId;
  await page.goto("/movement/player=dm/sheet");
  const open = page.getByRole("button", { name: "Open Scout" });
  await expect(page.getByRole("button", { name: "End Turn" })).toBeVisible();
  await open.click();
  const movement = page.getByRole("region", { name: "Movement", exact: true });
  await movement.getByLabel("Dash speed").selectOption("fly");
  const dash = movement.getByRole("button", { name: "Dash", exact: true });
  await dash.click();
  await expect(movement).toContainText("Speed 30 ft · Dash +50 ft");
  await expect(dash).toBeDisabled();
  async function check() {
    await movement.getByText("Check Opportunity Attack").click();
    await movement.getByLabel("Movement source").selectOption("own");
    await movement.getByLabel("Leaving reach?").selectOption("true");
    await movement.getByLabel("Attacker sees mover?").selectOption("true");
    await movement.getByRole("button", { name: "Check departure" }).click();
  }
  await check();
  await expect(movement.getByRole("status")).toContainText("Provokes");
  await movement.getByLabel("Attacker sees mover?").selectOption("false");
  await expect(movement.getByRole("status")).toHaveCount(0);
  await movement.getByRole("button", { name: "Check departure" }).click();
  await expect(movement.getByRole("status")).toContainText("No ordinary");
  const bonus = movement.getByRole("button", { name: "Disengage · Bonus Action" });
  await bonus.click();
  await expect(movement).toContainText("Disengaged for the rest of this turn");
  await page.reload();
  await expect(page.getByRole("button", { name: "End Turn" })).toBeVisible();
  await open.click();
  await expect(movement).toContainText("Dash +50 ft");
  await expect(bonus).toBeDisabled();
  await check();
  await expect(movement.getByRole("status")).toContainText("No ordinary");
  expect((await request.post(base + "/encounter/advance", { params: { playerKey: "dm", turnId } })).ok()).toBeTruthy();
  await expect(movement).toBeVisible();
  await expect(movement).not.toContainText("Dash +50 ft");
  await expect(movement).not.toContainText("Disengaged for the rest");
});
