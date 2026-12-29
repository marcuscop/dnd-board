import { expect, test } from "@playwright/test";

test("DM records willing rollers and owners see recovery and Long Rest charges", async ({ page, context, request }) => {
  const base = "/api/rooms/optional-recovery/sheet/";
  await page.goto("/optional-recovery/player=dm/sheet");
  for (const path of ["player-1/resources/focusPoints", "player-2/resources/rage"]) {
    expect((await request.post(base + path + "?playerKey=dm&currentUses=0")).ok()).toBeTruthy();
  }
  expect((await request.post(base + "player-1/hp?playerKey=dm", { data: { current: 2 } })).ok()).toBeTruthy();
  const owner = await context.newPage();
  await owner.goto("/optional-recovery/player=player-1/sheet");
  await owner.getByRole("button", { name: "Open Rose" }).click();
  const charges = owner.locator(".sheet-charges");
  await expect(charges).toContainText("Focus Points 0/15");
  await page.getByRole("button", { name: "Encounter", exact: true }).click();
  const setup = page.getByRole("dialog", { name: "Encounter setup" });
  for (const name of ["Rose", "Guard"]) {
    await setup.locator(".encounter-participant-picker").getByRole("checkbox", { name, exact: true }).check();
  }
  const metabolism = setup.getByRole("checkbox", { name: /Rose · Uncanny Metabolism/ });
  const rage = setup.getByRole("checkbox", { name: /Guard · Persistent Rage/ });
  await expect(metabolism).not.toBeChecked();
  await expect(rage).not.toBeChecked();
  await setup.getByRole("button", { name: "Roll Initiative" }).click();
  await expect(charges).toContainText("Focus Points 4/15");
  await expect(charges).toContainText("Uncanny Metabolism 1/1");
  await rage.check();
  await metabolism.check();
  await setup.getByText("Rolled at the table").click();
  await setup.getByLabel("Rose rolled").check();
  await expect(rage).toHaveCount(0);
  await setup.getByLabel("player-1 initiative").fill("19");
  await expect(metabolism).toBeChecked();
  await setup.getByRole("button", { name: "Record table rolls" }).click();
  await expect(setup).toContainText("Rose · Table roll recorded · Recovered Focus Points (15/15)");
  await expect(setup).toContainText(/Uncanny Metabolism · d10 rolled \d+ \+ 15 · healed \d+ HP/);
  await expect(metabolism).toHaveCount(0);
  await expect(rage).not.toBeChecked();
  await expect(charges).toContainText("Uncanny Metabolism 0/1");
  await rage.check();
  await setup.getByRole("button", { name: "Roll Initiative" }).click();
  await expect(setup).toContainText("Guard · Recovered Rage (5/5)");
  await expect(rage).toHaveCount(0);
});
