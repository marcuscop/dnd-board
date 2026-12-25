import { expect, test } from "@playwright/test";

test("DM settles a tie and corrects an action budget across reload", async ({ page }, info) => {
  await page.goto(`/order-${info.repeatEachIndex}-${info.retry}/player=dm/sheet`);
  const encounter = page.getByRole("button", { name: "Encounter", exact: true });
  await expect(encounter.locator("svg")).toBeVisible();
  await encounter.click();
  const setup = page.getByRole("dialog", { name: "Encounter setup" });
  await expect(setup).toContainText("Players settle ties");
  const picker = setup.locator(".encounter-participant-picker");
  const clear = setup.getByRole("button", { name: "Clear all" });
  if (await clear.isEnabled()) await clear.click();
  const cards = page.locator(".sheet-card[data-targetable]");
  await expect(page.locator(".sheet-shell")).toHaveAttribute("data-choosing", "true");
  await page.keyboard.press("/");
  await expect(page.locator(".quick-dialog[open]")).toHaveCount(0);
  await expect(page.locator(".sheet-header")).toHaveAttribute("inert", "");
  await cards.first().locator(".sheet-portrait").click();
  await cards.nth(1).locator(".text-button").click();
  await expect(picker.getByRole("checkbox").first()).toBeChecked();
  await expect(setup.locator(".encounter-order > div")).toHaveCount(2);
  await cards.first().locator(".sheet-portrait").click();
  await expect(picker.getByRole("checkbox").first()).not.toBeChecked();
  await expect(setup.locator(".encounter-order > div")).toHaveCount(1);
  await picker.getByRole("checkbox").first().check();
  const rows = setup.locator(".encounter-order > div");
  const name = await rows.nth(1).locator("span").first().innerText();
  await rows.nth(1).getByRole("spinbutton").fill("18");
  await expect(rows.first().locator("span").first()).toHaveText(name);
  await rows.nth(1).getByRole("spinbutton").fill("18");
  await rows.first().getByRole("button", { name: "Move later" }).click();
  await expect(rows.nth(1).locator("span").first()).toHaveText(name);
  await rows.nth(1).getByRole("button", { name: "Move earlier" }).click();
  await setup.getByRole("button", { name: "Start", exact: true }).click();
  await expect(page.locator(".encounter-queue .current")).toContainText(name);
  const edit = page.getByRole("button", { name: "Edit Encounter" });
  await expect(edit.locator("svg")).toBeVisible();
  await edit.click();
  const action = setup.locator(".encounter-budgets > div").first().locator(".encounter-budget").filter({ hasText: /^action/ });
  await action.getByRole("button", { name: "-", exact: true }).click();
  await expect(action).toContainText("0/1");
  await page.reload();
  await edit.click();
  await expect(action).toContainText("0/1");
  await expect(page.locator(".encounter-queue .current")).toContainText(name);
  await setup.getByRole("button", { name: "Close encounter setup" }).click();
  const turn = page.getByRole("button", { name: "End Turn", exact: true });
  const end = page.getByRole("button", { name: "End Encounter" });
  await expect(end.locator("svg")).toBeVisible();
  await expect(turn).toHaveCSS("border-radius", "50%");
  for (const width of [390, 1280]) {
    await page.setViewportSize({ width, height: 850 });
    const queue = await page.locator(".encounter-queue").boundingBox();
    const buttons = await Promise.all([turn, edit, end].map(button => button.boundingBox()));
    for (const box of buttons) {
      expect(box!.y).toBeGreaterThan(queue!.y + queue!.height);
      expect(box!.y + box!.height / 2).toBeCloseTo(buttons[0]!.y + buttons[0]!.height / 2);
      expect(box!.x + box!.width).toBeLessThanOrEqual(width);
    }
  }
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  await page.route("**/encounter/advance?*", async route => {
    await gate;
    await route.fulfill({ status: 409, body: "Turn unchanged" });
  }, { times: 1 });
  await turn.click();
  await expect(turn).toHaveText("...");
  await expect(turn).toBeDisabled();
  await expect(end).toBeDisabled();
  release();
  await expect(page.locator(".encounter-error")).toHaveText("Turn unchanged");
  await expect(turn).toHaveText("End Turn");
  await turn.click();
  await expect(page.locator(".encounter-queue .current")).not.toContainText(name);
  await expect(turn).toHaveText("End Turn");
  await end.click();
  await expect(encounter).toBeVisible();
});
