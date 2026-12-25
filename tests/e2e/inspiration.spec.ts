import { expect, test } from "@playwright/test";

test("the DM grants Heroic Inspiration and Marina decides after seeing the die", async ({ page, context }, info) => {
  const room = `/inspiration-${info.repeatEachIndex}-${info.retry}`;
  await page.goto(`${room}/player=dm/sheet`);
  await page.getByRole("button", { name: "Open Marina" }).click();
  const grant = page.getByRole("group", { name: "Heroic Inspiration" });
  await expect(grant).toContainText("0/1");
  await grant.getByRole("button", { name: "+" }).click();
  await expect(grant).toContainText("1/1");
  await page.getByRole("button", { name: "Back to sheets" }).click();

  const player = await context.newPage();
  await player.goto(`${room}/player=Marina/sheet`);
  await player.getByRole("button", { name: "Open Marina" }).click();
  const resource = player.getByRole("group", { name: "Heroic Inspiration" });
  await expect(resource).toContainText("1/1");
  await expect(resource.getByRole("button")).toHaveCount(0);
  await expect(resource.getByRole("checkbox")).toHaveCount(0);

  const check = player.getByRole("button", { name: "Roll Check" }).first();
  const panel = player.getByRole("region", { name: "Heroic Inspiration for Marina" });
  await check.click();
  await expect(panel.getByRole("button", { name: /Reroll .*d20 rolled \d+/ })).toBeVisible();
  await expect(page.getByRole("region", { name: "Heroic Inspiration for Marina" })).toBeVisible();
  const board = await context.newPage();
  await board.goto(`${room}/player=Marina`);
  const boardPanel = board.getByRole("region", { name: "Heroic Inspiration for Marina" });
  await expect(boardPanel.getByRole("button", { name: "Keep roll" })).toBeVisible();
  const kept = player.waitForResponse(r => r.url().includes("/inspiration/"));
  await panel.getByRole("button", { name: "Keep roll" }).click();
  expect(new URL((await kept).url()).searchParams.has("dieIndex")).toBe(false);
  await expect(panel).toHaveCount(0);
  await expect(boardPanel).toHaveCount(0);
  await expect(resource).toContainText("1/1");

  await check.click();
  await expect(panel).toBeVisible();
  await player.getByRole("button", { name: "Back to sheets" }).click();
  const reroll = panel.getByRole("button", { name: /Reroll .*d20 rolled \d+/ });
  const original = (await reroll.innerText()).match(/rolled (\d+)/)?.[1];
  expect(original).toBeTruthy();
  const replaced = player.waitForResponse(r => r.url().includes("/inspiration/"));
  await reroll.click();
  expect(new URL((await replaced).url()).searchParams.get("dieIndex")).toBe("0");
  await expect(panel).toHaveCount(0);
  await expect(player.locator(".roll-log-row").filter({ hasText: `Heroic Inspiration ${original} →` })).toBeVisible();
  await player.getByRole("button", { name: "Open Marina" }).click();
  await expect(resource).toContainText("0/1");
});

test("the DM receives initiative totals after Marina keeps her die on the board", async ({ page, context }, info) => {
  const room = `/initiative-choice-${info.repeatEachIndex}-${info.retry}`;
  await page.goto(`${room}/player=dm/sheet`);
  await page.getByRole("button", { name: "Open Marina" }).click();
  const bonus = Number(await page.locator(".sheet-stat-row > div").filter({ hasText: "Initiative" }).locator("strong").innerText());
  const grant = page.getByRole("group", { name: "Heroic Inspiration" });
  await grant.getByRole("button", { name: "+" }).click();
  await expect(grant).toContainText("1/1");
  await page.getByRole("button", { name: "Back to sheets" }).click();

  const player = await context.newPage();
  await player.goto(`${room}/player=Marina`);
  await expect(player.getByText("You are Marina")).toBeVisible();
  await page.getByRole("button", { name: "Encounter", exact: true }).click();
  const setup = page.getByRole("dialog", { name: "Encounter setup" });
  await setup.getByRole("checkbox", { name: "Marina", exact: true }).check();
  const initiative = setup.locator(".encounter-order > div").filter({ hasText: "Marina" }).getByRole("spinbutton");
  await initiative.fill("-100");
  await setup.getByRole("button", { name: "Use Scores" }).click();
  await expect(initiative).not.toHaveValue("-100");
  await expect(setup).toBeVisible();
  const normal = Number(await initiative.inputValue());
  const surprised = setup.getByRole("checkbox", { name: "Surprised — Marina" });
  await surprised.check();
  await setup.getByRole("button", { name: "Use Scores" }).click();
  await expect(initiative).toHaveValue(String(normal - 5));
  await surprised.uncheck();
  await initiative.fill("-100");
  await setup.getByRole("button", { name: "Roll Initiative" }).click();
  const panel = player.getByRole("region", { name: "Heroic Inspiration for Marina" });
  await expect(panel).toBeVisible();
  await expect(setup).toBeHidden();
  const die = Number((await panel.getByRole("button", { name: /Reroll .*d20/ }).innerText()).match(/rolled (\d+)/)?.[1]);
  await panel.getByRole("button", { name: "Keep roll" }).click();
  await expect(initiative).toHaveValue(String(bonus + die));
  await expect(setup.getByRole("alert")).toHaveCount(0);
});

test("an inspired player can decline or pass a duplicate DM award from the overview", async ({ page, context }, info) => {
  const room = `/extra-inspiration-${info.repeatEachIndex}-${info.retry}`;
  await page.goto(`${room}/player=dm/sheet`);
  await page.getByRole("button", { name: "Open Marina" }).click();
  const resource = page.getByRole("group", { name: "Heroic Inspiration" });
  const grant = resource.getByRole("button", { name: "Award Inspiration" });
  await grant.click();
  await expect(resource).toContainText("1/1");

  const owner = await context.newPage();
  await owner.goto(`${room}/player=Marina/sheet`);
  await expect(owner.getByRole("button", { name: "Open Marina" })).toBeVisible();
  const panel = owner.getByRole("region", { name: "Extra Inspiration for Marina" });
  await grant.click();
  await panel.getByRole("button", { name: "Let it expire" }).click();
  await expect(panel).toHaveCount(0);
  await expect(grant).toBeEnabled();
  await grant.click();
  await panel.getByRole("button", { name: "Give to Edward" }).click();
  await expect(panel).toHaveCount(0);
  await expect(grant).toBeEnabled();
  await expect(resource).toContainText("1/1");
  await page.getByRole("button", { name: "Back to sheets" }).click();
  await page.getByRole("button", { name: "Open Edward" }).click();
  await expect(resource).toContainText("1/1");
});
