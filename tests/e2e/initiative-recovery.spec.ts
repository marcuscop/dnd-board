import { expect, test } from "@playwright/test";

test("only confirmed table rolls and completed app rolls restore Fate before Start", async ({ page, request }) => {
  const path = "/api/rooms/fate-order/sheet/player-1";
  const spend = async () => expect((await request.post(path + "/resources/boonOfFate?playerKey=dm&currentUses=0")).ok()).toBeTruthy();
  const balance = async () => {
    const { sheet } = await (await request.get(path + "?playerKey=player-1")).json();
    return sheet.resources.find((r: { id: string }) => r.id === "boonOfFate").currentUses;
  };
  await page.goto("/fate-order/player=dm/sheet");
  await page.getByRole("button", { name: "Encounter", exact: true }).click();
  await spend();
  const setup = page.getByRole("dialog", { name: "Encounter setup" });
  const picker = setup.locator(".encounter-participant-picker");
  for (const name of ["Rose", "Guard"]) await picker.getByRole("checkbox", { name, exact: true }).check();
  await setup.getByRole("button", { name: "Use Scores" }).click();
  const rose = setup.getByLabel("player-1 initiative");
  await expect(rose).toHaveValue("10");
  await rose.fill("17");
  await setup.getByText("Rolled at the table").click();
  const record = setup.getByRole("button", { name: "Record table rolls" });
  await expect(record).toBeDisabled();
  await setup.getByLabel("Rose rolled").check();
  await expect(setup.getByRole("button", { name: "Start", exact: true })).toBeDisabled();
  expect(await balance()).toBe(0);
  await record.click();
  await expect(setup).toContainText("Rose · Table roll recorded · Recovered Boon of Fate (1/1)");
  await expect(rose).toHaveValue("17");
  await expect(record).toBeDisabled();
  await spend();
  await setup.getByRole("button", { name: "Roll Initiative" }).click();
  await expect(setup).toContainText("Rose · Recovered Boon of Fate (1/1)");
  expect(await balance()).toBe(1);
  await spend();
  await setup.getByRole("button", { name: "Start", exact: true }).click();
  await expect(page.locator(".encounter-queue li")).toHaveCount(2);
  await page.reload();
  expect(await balance()).toBe(0);
});
