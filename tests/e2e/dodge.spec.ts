import { expect, test } from "@playwright/test";

test("Dodge survives reload and the DM decides sight when dropping an attack", async ({ page, request }) => {
  const base = "/api/rooms/dodge";
  const started = await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  });
  const advance = async (turnId: string) => {
    const response = await request.post(base + "/encounter/advance", { params: { playerKey: "dm", turnId } });
    return (await response.json()).encounter.turnId;
  };
  await page.goto("/dodge/player=dm/sheet");
  const scout = page.getByRole("button", { name: "Open Scout" });
  await scout.click();
  await page.getByRole("button", { name: "Dodge", exact: true }).click();
  await expect(page.getByText(/Dodging until your next turn/)).toBeVisible();
  await page.reload();
  await expect(page.getByText("Dodging", { exact: true })).toBeVisible();
  const turnId = await advance((await started.json()).encounter.turnId);
  await page.getByRole("button", { name: "Open Marina" }).click();
  const row = page.locator(".attack-actions").filter({ hasText: "Unarmed Strike" });
  await row.getByRole("button", { name: "Attack", exact: true }).click();
  await expect(row.locator(".roll-card.draggable")).toBeVisible();
  await page.getByRole("button", { name: "Back to sheets" }).click();
  await expect(page.locator(".sheet-sections")).toHaveAttribute("aria-busy", "false");
  const roll = page.locator(".sheet-card .roll-card.draggable");
  async function drop() {
    const dataTransfer = await page.evaluateHandle(() => new DataTransfer());
    await roll.dispatchEvent("dragstart", { dataTransfer });
    const card = page.locator(".sheet-card").filter({ has: scout });
    await expect(card).toHaveClass(/drop-ready/);
    await scout.dispatchEvent("dragenter", { dataTransfer });
    await scout.dispatchEvent("dragover", { dataTransfer });
    await expect(card).toHaveClass(/drop-target/);
    await scout.dispatchEvent("drop", { dataTransfer });
    await roll.dispatchEvent("dragend", { dataTransfer });
    await dataTransfer.dispose();
  }
  await drop();
  const dialog = page.getByRole("dialog", { name: "Can Scout see the attacker?" });
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await page.getByRole("button", {name:"Settings"}).click();
  await page.getByText("Action review", {exact:true}).click();
  await page.getByLabel(/Ask about sight on attack drops/).check();
  await page.getByRole("button", {name:"Close settings"}).click();
  await drop();
  const ruling = page.getByRole("dialog", {name:"Attack against Scout"});
  await ruling.getByLabel("Attacker’s view of target").selectOption("absent");
  await ruling.getByLabel("Defender sees attacker?").selectOption("yes");
  const resolved = page.waitForResponse(r => new URL(r.url()).pathname.endsWith("/resolve"));
  await ruling.getByRole("button", {name:"Resolve attack"}).click();
  const result = (await (await resolved).json()).resolution.roll;
  expect(result.d20Disadvantage).toBe(true);
  expect(result.attackHit).toBe(false);
  expect(result.targetSight).toBe("absent");
  await advance(turnId);
  await expect(page.getByText("Dodging", { exact: true })).toHaveCount(0);
});
