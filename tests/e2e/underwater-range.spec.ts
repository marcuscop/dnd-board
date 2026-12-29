import { expect, test } from "@playwright/test";

test("underwater throw binds the selected target and the DM's final range", async ({ page, context, request }) => {
  const base = "/api/rooms/underwater-range";
  expect((await request.post(base + "/sheet/player-1/underwater?playerKey=dm&active=true")).ok()).toBeTruthy();
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=approval")).ok()).toBeTruthy();
  const dm = await context.newPage();
  await dm.goto("/underwater-range/player=dm/sheet");
  await page.goto("/underwater-range/player=player-1/sheet");
  const dialog = page.getByRole("dialog", { name: "Quick action for Rose" });
  await page.getByLabel("Search actions for Rose").fill("dagger");
  await dialog.getByRole("option", { name: /^Dagger/ }).click();
  const distance = dialog.getByLabel("Underwater distance (ft)");
  await expect(distance).toHaveCount(0);
  await dialog.getByLabel("Attack option").selectOption("throwDexterity");
  await page.getByRole("button", { name: "Target Guard" }).click();
  await distance.fill("61");
  await expect(dialog.getByRole("button", { name: "Send to DM" })).toBeDisabled();
  await distance.fill("20");
  await expect(dialog.getByText("Disadvantage", { exact: true })).toBeVisible();
  await dialog.getByRole("button", { name: "Send to DM" }).click();
  const proposal = dm.getByRole("article", { name: "Pending action" });
  const feet = proposal.getByLabel("Underwater distance (ft)");
  await expect(feet).toHaveValue("20");
  await feet.fill("21");
  await expect(proposal.getByText(/Automatic miss/)).toBeVisible();
  await proposal.getByRole("button", { name: "Approve" }).click();
  await expect(proposal).toHaveCount(0);
  await expect(page.locator(".roll-card").filter({ hasText: "automatic miss at 21 ft" }).first()).toBeVisible();
});

test("a readied throw measures distance when the trigger finishes", async ({ page, request }) => {
  const base = "/api/rooms/underwater-ready";
  const rose = base + "/sheet/player-1";
  expect((await request.post(rose + "/underwater?playerKey=dm&active=true")).ok()).toBeTruthy();
  const start = await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  });
  const { turnId } = (await start.json()).encounter;
  expect((await request.post(rose + "/ready", { params: { playerKey: "player-1", turnId },
    data: { response: "attack", trigger: "The bell rings", perceivable: true } })).ok()).toBeTruthy();
  expect((await request.post(base + "/encounter/advance", { params: { playerKey: "dm", turnId } })).ok()).toBeTruthy();
  await page.goto("/underwater-ready/player=player-1/sheet");
  await page.getByLabel("Search actions for Rose").fill("Use readied Attack");
  const dialog = page.getByRole("dialog", { name: "Quick action for Rose" });
  await dialog.getByRole("option", { name: /Use readied Attack/ }).click();
  await page.getByRole("button", { name: "Target Guard" }).click();
  await dialog.getByRole("combobox", { name: "Attack", exact: true }).selectOption("attack-dagger");
  await dialog.getByLabel("Weapon option").selectOption("throwStrength");
  await dialog.getByLabel("Underwater distance (ft)").fill("60");
  await expect(dialog.getByLabel("Within 5 feet?")).toHaveCount(0);
  await dialog.getByLabel("Target is eligible").check();
  await dialog.getByLabel("This trigger just finished.").check();
  await dialog.getByRole("button", { name: "Spend Reaction and attack" }).click();
  await expect(dialog).toHaveCount(0);
  await expect(page.locator(".roll-card").filter({ hasText: "automatic miss at 60 ft" }).first()).toBeVisible();
});

test("True Strike uses the selected bow's underwater range", async ({ page, request }) => {
  const base = "/api/rooms/underwater-spell";
  expect((await request.post(base + "/sheet/player-1/underwater?playerKey=dm&active=true")).ok()).toBeTruthy();
  await page.goto("/underwater-spell/player=player-1/sheet");
  await page.getByLabel("Search actions for Rose").fill("True Strike");
  const dialog = page.getByRole("dialog", { name: "Quick action for Rose" });
  await dialog.getByRole("option", { name: /^True Strike/ }).click();
  await page.getByRole("button", { name: "Target Guard" }).click();
  await expect(dialog).toContainText("Normal 80 ft · Maximum 320 ft");
  await dialog.getByLabel("Underwater distance (ft)").fill("81");
  await dialog.getByRole("button", { name: /Confirm action/ }).click();
  await expect(dialog).toHaveCount(0);
  await expect(page.locator(".roll-card").filter({ hasText: "automatic miss at 81 ft" }).first()).toBeVisible();
});
