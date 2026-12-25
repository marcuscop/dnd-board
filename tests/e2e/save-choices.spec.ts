import { expect, test } from "@playwright/test";

test("a player opts into save choices, declines from the board, then rolls from the overview", async ({ page, context }, info) => {
  const room = `/save-choice-${info.repeatEachIndex}-${info.retry}`;
  await page.goto(`${room}/player=Marina/sheet`);
  const open = page.getByRole("button", { name: "Open Marina" });
  const setting = page.getByRole("checkbox", { name: "Ask before saving throws" });
  const choice = page.getByRole("region", { name: "Saving throw for Marina" });
  const row = page.locator(".saving-throw-row").first();
  const save = row.getByRole("button", { name: "Roll Save" });
  await open.click();
  await expect(setting).not.toBeChecked();
  await save.click();
  await expect(row.locator(".die-badge")).toBeVisible();
  await expect(row.locator(".roll-success, .roll-failure")).toHaveCount(0);
  await expect(choice).toHaveCount(0);
  await setting.click();
  await expect(setting).toBeChecked();
  await page.reload();
  await open.click();
  await expect(setting).toBeChecked();
  await save.click();
  await expect(choice).toBeVisible();

  const board = await context.newPage();
  await board.goto(`${room}/player=Marina`);
  const boardChoice = board.getByRole("region", { name: "Saving throw for Marina" });
  await expect(board.locator(".roll-decision:modal")).toBeVisible();
  await boardChoice.getByRole("button", { name: "Fail without rolling" }).click();
  await expect(choice).toHaveCount(0);
  const result = row.locator(".roll-card").filter({ hasText: /voluntary failure/i });
  await expect(result).toBeVisible();
  await expect(result.locator(".roll-failure")).toHaveText("Failure");
  await expect(result.locator(".die-badge")).toHaveCount(0);

  await save.click();
  await expect(choice).toBeVisible();
  await expect(page.locator(".roll-decision:modal")).toBeVisible();
  const rolled = page.waitForResponse(response => response.url().includes("/save-choices/"));
  await choice.getByRole("button", { name: "Roll", exact: true }).click();
  expect((await rolled).ok()).toBeTruthy();
  await expect(boardChoice).toHaveCount(0);
  await expect(page.locator(".roll-decision")).toHaveCount(0);
  await expect(row.locator(".die-badge")).toBeVisible();
});
