import { expect, test } from "@playwright/test";

test("the attacker decides a lethal hit and can select the knocked-out patient inline", async ({ page, request }) => {
  const base = "/api/rooms/knockout";
  expect((await request.post(base + "/sheet/player-2/hp?playerKey=dm", { data: { current: 1 } })).ok()).toBeTruthy();
  await page.goto("/knockout/player=player-1/sheet");
  const quick = page.getByRole("searchbox", { name: "Search actions for Scout" });
  await expect(quick).toBeVisible();
  // Attack until the first hit. A miss must leave the target at 1 HP.
  for (let i = 0; i < 20; ++i) {
    const response = await request.post(base + "/sheet/player-1/rolls/attack", {
      params: { playerKey: "player-1", attackId: "unarmedStrike", targets: JSON.stringify(["player-2"]) }
    });
    expect(response.ok()).toBeTruthy();
    const state = await (await request.get(base + "/sheet?playerKey=player-1")).json();
    expect(state.sheets.find((s: { id: string }) => s.id === "player-2").hp.current).toBe(1);
    if (state.pendingSaveChoices.length) break;
  }
  const choice = page.getByRole("region", { name: "Knockout choice for Scout" });
  await expect(choice).toContainText("Marina");
  await expect(choice.getByRole("button", { name: "Apply normal damage" })).toBeVisible();
  await choice.getByRole("button", { name: "Knock out" }).click();
  await expect(choice).toHaveCount(0);
  await page.reload();
  await quick.click();
  const dialog = page.getByRole("dialog", { name: "Quick action for Scout" });
  await dialog.getByLabel("Find an action").fill("wake");
  await dialog.getByRole("option", { name: /First aid/ }).click();
  await page.getByRole("button", { name: "Target Marina" }).click();
  await expect(dialog.getByRole("combobox", { name: "Patient" })).toHaveValue("player-2");
  await dialog.getByLabel(/reach this patient/).check();
  await expect(dialog.getByRole("button", { name: "Spend action and roll Medicine" })).toBeEnabled();

  const state = async () => (await request.get(base + "/sheet?playerKey=dm")).json();
  const { restTiming } = await state();
  expect((await request.post(base + "/time?playerKey=dm", {
    data: { minutes: 35, revision: restTiming.revision }
  })).ok()).toBeTruthy();
  await page.goto("/knockout/player=dm/sheet");
  await page.getByRole("button", { name: "Short Rest", exact: true }).click();
  const rest = page.getByRole("dialog", { name: "Short Rest" });
  await expect(rest).toContainText("Select only characters");
  const others = rest.locator(".rest-panel-character-heading").filter({ hasNotText: "Marina" });
  for (const other of await others.all()) await other.getByRole("checkbox").uncheck();
  const credit = rest.getByLabel("Count 35 min of uninterrupted knockout rest · advance 25 min");
  await expect(credit).not.toBeChecked();
  await credit.check();
  await rest.getByRole("button", { name: "Complete Rest" }).click();
  await expect(rest).toHaveCount(0);
  const after = await state();
  expect(after.restTiming.trackedSeconds).toBe(restTiming.trackedSeconds + 3600);
  const patient = after.sheets.find((s: { id: string }) => s.id === "player-2");
  expect(patient.knockoutResting).toBeUndefined();
  expect(patient.conditions).toContain("prone");
});
