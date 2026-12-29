import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

test("the DM sheet serves the sword PNG from its icon link", async ({ page }) => {
  await page.goto("/test-campaign/player=dm/sheet");
  const icon = page.locator('link[rel="icon"]');
  const href = await icon.evaluate((link: HTMLLinkElement) => link.href);
  const response = await page.request.get(href);
  expect(response.headers()["content-type"]).toContain("image/png");
  expect((await response.body()).equals(readFileSync("src/favicon.png"))).toBe(true);
});

test("board view loads the table, party, and DM controls", async ({ page }) => {
  await page.goto("/test-campaign/player=dm");

  await expect(page.getByRole("heading", { name: "DnD Board" })).toBeVisible();
  await expect(page.getByText("You are DM")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Party" })).toBeVisible();
  await expect(page.getByText("Marina")).toBeVisible();
  await expect(page.getByRole("button", { name: "Clear Scene" })).toBeVisible();
  await expect(page.locator("canvas")).toBeVisible();
  await expect(page.getByText(/connected .* connected/)).toBeVisible();
});

test("room state updates do not rewrite the browser URL", async ({ page }) => {
  await page.addInitScript(() => {
    const originalReplaceState = window.history.replaceState.bind(window.history);
    let replaceStateCount = 0;
    window.history.replaceState = (...args) => {
      replaceStateCount += 1;
      return originalReplaceState(...args);
    };
    Object.defineProperty(window, "__replaceStateCount", {
      get: () => replaceStateCount
    });
  });

  await page.goto("/test-campaign/player=Marina");
  await expect(page.getByRole("heading", { name: "DnD Board" })).toBeVisible();
  await page.waitForTimeout(1800);

  await expect.poll(async () => page.evaluate(() => (window as Window & { __replaceStateCount?: number }).__replaceStateCount ?? 0)).toBe(0);
  await expect(page).toHaveURL(/\/test-campaign\/player=Marina$/);
});

test("sheet view opens a character and creates roll cards", async ({ page }) => {
  await page.goto("/test-campaign/player=Marina/sheet");

  await expect(page.getByRole("heading", { name: "Character Sheets" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Marina", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Open Marina" }).click();

  await expect(page.getByRole("heading", { name: "Marina" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Saving Throws" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Attacks" })).toBeVisible();

  await page.getByRole("button", { name: "Roll Check" }).first().click();
  await expect(page.locator(".roll-card", { hasText: "Strength Check" }).filter({ hasText: "Strength" })).toBeVisible();

  await page.getByRole("button", { name: "Roll Save" }).first().click();
  await expect
    .poll(async () => page.locator(".roll-card", { hasText: "Strength" }).count())
    .toBeGreaterThanOrEqual(2);

  await page.getByRole("button", { name: "Attack", exact: true }).first().click();
  await expect(page.locator(".roll-card", { hasText: "Longsword" }).filter({ hasText: "Attacks" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Short Rest" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Long Rest" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Level up Marina" })).toHaveCount(0);
});

test("DM can rest all character sheets from the sheet overview", async ({ page }) => {
  await page.goto("/test-campaign/player=dm/sheet");

  await expect(page.getByRole("button", { name: "Short Rest" }).locator("svg")).toBeVisible();
  await expect(page.getByRole("button", { name: "Long Rest" }).locator("svg")).toBeVisible();
  await expect(page.getByRole("button", { name: "Level up Marina" })).toHaveCount(0);
  await page.getByRole("button", { name: "Settings" }).click();
  await page.getByText("Character levels", { exact: true }).click();
  await expect(page.getByRole("button", { name: "Level up Marina" })).toBeVisible();
  await page.getByRole("button", { name: "Add new character" }).click();
  await expect(page.getByRole("dialog", { name: "Add new character" }).getByText("Create Character")).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Long Rest" }).click();
  const longRest = page.getByRole("dialog", { name: "Long Rest" });
  await expect(longRest).toContainText("16 hours elapsed between the end of the previous Long Rest and the start of this one");
  await longRest.getByText("Interruptions", { exact: true }).click();
  await expect(longRest.getByText(/add 1 hour per interruption/)).toBeVisible();
  await longRest.getByRole("button", { name: "Cancel" }).click();
  await page.getByRole("button", { name: "Short Rest" }).click();
  await expect(page.getByRole("dialog", { name: "Short Rest" })).toContainText("1 hour of light activity");
  await expect(page.getByRole("dialog", { name: "Short Rest" }).getByRole("spinbutton").first()).toBeVisible();
  await page.getByRole("button", { name: "Complete Rest" }).click();

  await page.getByRole("button", { name: "Open Marina" }).click();
  await expect(page.getByRole("dialog", { name: "Marina character sheet" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Level up Marina" })).toHaveCount(0);
  const progressionSelect = page.locator(".progression-choice").getByRole("combobox").first();
  if ((await progressionSelect.count()) > 0) {
    await progressionSelect.selectOption({ index: 1 });
    const selectedProgressionValue = await progressionSelect.inputValue();
    await page.waitForTimeout(1800);
    await expect(progressionSelect).toHaveValue(selectedProgressionValue);
  }
  await expect(page.getByRole("button", { name: "Short Rest" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Long Rest" })).toHaveCount(0);

  const abilityStepper = page.getByRole("heading", { name: "Abilities" }).locator("..").locator(".stepper").first();
  const initialUses = await abilityStepper.locator("strong").innerText();
  const [currentUses, maxUses] = initialUses.split("/").map((value) => Number(value));
  await abilityStepper.getByRole("button", { name: "-" }).click();
  await expect(abilityStepper.locator("strong")).toHaveText(`${currentUses - 1}/${maxUses}`);

  await page.getByRole("button", { name: "Back to sheets" }).click();
  await page.getByRole("button", { name: "Short Rest" }).click();
  await page.getByRole("button", { name: "Complete Rest" }).click();
  await page.getByRole("button", { name: "Open Marina" }).click();
  await expect(page.getByRole("heading", { name: "Abilities" }).locator("..").locator(".stepper").first().locator("strong")).toHaveText(`${maxUses}/${maxUses}`);
});

test("sheet roll cards distinguish draggable target rolls and can be cleared", async ({ page }) => {
  await page.goto("/test-campaign/player=dm/sheet");
  await page.getByRole("button", { name: "Open Marina" }).click();

  await page.getByRole("button", { name: "Roll Check" }).first().click();
  const checkRoll = page.locator(".roll-card", { hasText: "Strength Check" }).first();
  await expect(checkRoll).toBeVisible();
  await expect(checkRoll).not.toHaveClass(/draggable/);

  await page.getByRole("button", { name: "Attack", exact: true }).first().click();
  const attackRoll = page.locator(".roll-card", { hasText: "Longsword" }).filter({ hasText: "Attacks" }).first();
  await expect(attackRoll).toBeVisible();
  await expect(attackRoll).toHaveClass(/draggable/);

  await page.getByRole("button", { name: "Clear Rolls" }).click();
  await expect(page.locator(".roll-card")).toHaveCount(0);
});

test("self healing rolls stay visible as resolved sheet rolls", async ({ page }) => {
  await page.goto("/test-campaign/player=dm/sheet");
  await page.getByRole("button", { name: "Open Marina" }).click();

  const secondWindRow = page.locator(".resource-row", { hasText: "Second Wind" });
  await secondWindRow.getByRole("button", { name: "Roll" }).click();
  const secondWindRoll = secondWindRow.locator(".roll-card", { hasText: "Second Wind" });
  await expect(secondWindRoll).toBeVisible();
  await expect(secondWindRoll).not.toHaveClass(/draggable/);

  await page.getByRole("button", { name: "Clear Rolls" }).click();
  await expect(page.locator(".roll-card", { hasText: "Second Wind" })).toHaveCount(0);
});

test("sheet view shows Monster Hunter spells and restores long-rest spell uses", async ({ page }) => {
  await page.goto("/spell-test-campaign/player=dm/sheet");

  await page.getByRole("button", { name: "Open Voss" }).click();
  await expect(page.getByRole("heading", { name: "Spells" })).toBeVisible();
  await expect(page.locator(".spell-row", { hasText: "Detect Magic" })).toBeVisible();
  await expect(page.locator(".spell-row", { hasText: "Protection from Evil and Good" })).toBeVisible();
  await expect(page.getByText(/Monster Hunter .* Level 1 .* Wisdom .* Ritual .* Concentration/)).toBeVisible();

  await page.locator(".spell-row", { hasText: "Protection from Evil and Good" }).getByRole("button", { name: "-" }).click();
  await expect(page.locator(".spell-row", { hasText: "Protection from Evil and Good" }).getByText("0/1")).toBeVisible();

  await page.getByRole("button", { name: "Back to sheets" }).click();
  await page.getByRole("button", { name: "Long Rest" }).click();
  await page.getByRole("button", { name: "Complete Rest" }).click();
  await page.getByRole("button", { name: "Open Voss" }).click();
  await expect(page.locator(".spell-row", { hasText: "Protection from Evil and Good" }).getByText("1/1")).toBeVisible();
});

test("a player can pair a skill with another ability and see the result", async ({ page }) => {
  await page.goto("/test-campaign/player=Marina/sheet");
  await page.getByRole("button", { name: "Open Marina" }).click();
  await page.getByLabel("Skill for checks").selectOption("intimidation");
  await page.getByLabel("Check or save DC").fill("0");
  await expect(page.getByRole("button", { name: "Roll Check" }).first()).toBeDisabled();
  await expect(page.getByRole("button", { name: "Roll Save" }).first()).toBeDisabled();
  await page.getByLabel("Check or save DC").fill("99");
  const response = page.waitForResponse(r => r.url().includes("/rolls/ability-check?"));
  await page.getByRole("button", { name: "Roll Check" }).first().click();
  const result = await response;
  expect(result.ok()).toBeTruthy();
  expect(new URL(result.url()).searchParams.get("skill")).toBe("intimidation");
  await expect(page.locator(".roll-card").filter({ hasText: /Intimidation/i }).filter({ hasText: "Failure" }).first()).toBeVisible();
});

test("tool and skill training grant Advantage until cancelled by a condition", async ({ page }) => {
  await page.goto("/test-campaign/player=Marina/sheet");
  await page.getByRole("button", { name: "Open Marina" }).click();
  const tools = page.getByLabel("Tool for checks");
  await expect(tools.locator('option[value="diceSet"]')).toHaveText(/Dice Set · Trained/i);
  await expect(tools.locator('option[value="herbalismKit"]')).toHaveText(/Herbalism Kit · Untrained/i);
  await tools.selectOption("diceSet");
  await expect(page.getByText(/Confirm with the DM that the tool is available/)).toBeVisible();
  await page.getByLabel("Skill for checks").selectOption("intimidation");

  const roll = async () => {
    const response = page.waitForResponse(r => r.url().includes("/rolls/ability-check?"));
    await page.getByRole("button", { name: "Roll Check" }).first().click();
    const result = await response;
    expect(result.ok()).toBeTruthy();
    expect(new URL(result.url()).searchParams.get("tool")).toBe("diceSet");
    expect(new URL(result.url()).searchParams.has("task")).toBe(false);
    return (await result.json()).roll;
  };
  const trained = await roll();
  expect(trained.toolAdvantage).toBe(true);
  expect(trained.dice).toHaveLength(2);
  const logs = page.locator(".roll-log-row").filter({ hasText: "Advantage from skill and tool proficiency" });
  await expect(logs.first()).toBeVisible();

  const poisoned = page.getByRole("button", { name: "Poisoned", exact: true });
  await poisoned.click();
  try {
    await expect(poisoned).toHaveClass(/active/);
    expect((await roll()).dice).toHaveLength(1);
    await expect(logs.filter({ hasText: "Disadvantage from Poisoned" }).first()).toContainText("Advantage and Disadvantage cancel");
  } finally {
    await poisoned.click();
    await expect(poisoned).not.toHaveClass(/active/);
  }
  const response = page.waitForResponse(r => r.url().includes("/rolls/saving-throw?"));
  await page.getByRole("button", { name: "Roll Save" }).first().click();
  const params = new URL((await response).url()).searchParams;
  expect(params.has("skill")).toBe(false);
  expect(params.has("tool")).toBe(false);

  await expect(page.getByText("Utilize · 1 Action")).toBeVisible();
  const sword = page.locator(".equipment-row").filter({ hasText: "Longsword" });
  await sword.getByRole("combobox").selectOption("carried");
  try {
    await expect(sword).toContainText("Weapon · Carried");
    await page.getByLabel("Tool task").selectOption("1");
    await page.getByLabel(/Use a shared Dice Set/).check();
    await page.getByLabel("Public game label").fill("Tavern");
    await page.getByLabel(/Confirm access to this game/).check();
    await page.getByLabel("Check or save DC").fill("99");
    const taskResponse = page.waitForResponse(r => r.url().includes("/rolls/ability-check?"));
    await page.getByRole("button", { name: "Win the game · Wisdom DC 20" }).click();
    const taskResult = await taskResponse;
    expect(taskResult.ok()).toBeTruthy();
    expect(Object.fromEntries(new URL(taskResult.url()).searchParams)).toMatchObject({
      ability: "wisdom", difficultyClass: "20", skill: "intimidation", tool: "diceSet", task: "1"
    });
    await expect(page.locator(".roll-log-row").filter({ hasText: "Win the game" }).first()).toBeVisible();
  } finally {
    await sword.getByRole("combobox").selectOption("mainHand");
    await expect(sword).toContainText("Weapon · Main Hand");
  }
});

test("a rejected new character keeps the draft open for correction", async ({ page }) => {
  await page.goto("/test-campaign/player=dm/sheet");
  await page.route("**/characters?playerKey=dm", route => route.fulfill({
    status: 409, json: { detail: "Choose another slot" }
  }));
  await page.getByRole("button", { name: "Settings" }).click();
  await page.getByRole("button", { name: "Add new character" }).click();
  const builder = page.getByRole("dialog", { name: "Add new character" });
  const field = builder.getByLabel("Name", { exact: true });
  await field.fill("Ember");
  await builder.getByRole("button", { name: "Create Character" }).click();
  await expect(builder.getByRole("alert")).toContainText("Choose another slot");
  await expect(field).toHaveValue("Ember");
});
