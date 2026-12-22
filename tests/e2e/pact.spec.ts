import { expect, test } from "@playwright/test";

test("spend Pact slots separately from equal-level spellcasting slots", async ({ page, request }) => {
  const base = "/api/rooms/pact/sheet/player-1";
  expect((await request.post(base + "/resources/sorceryPoints?playerKey=dm&currentUses=0")).ok()).toBeTruthy();
  const open = async () => {
    await page.goto("/pact/player=player-1/sheet");
    await page.getByRole("button", { name: "Open Mara" }).click();
  };
  await open();
  await page.getByLabel("Resource exchange").selectOption("fontOfMagic-pactMagicSlots-sorceryPoints");
  await page.getByRole("button", { name: "Confirm exchange" }).click();
  await expect(page.getByRole("status").filter({hasText: "Sorcery Points +3"})).toBeVisible();
  await open();
  await page.getByLabel("Casting source").selectOption("pact-comprehendLanguages-3");
  await page.getByRole("button", { name: /Cast · .*Pact Magic/ }).click();
  await expect(page.getByRole("status").filter({hasText: /literal/})).toBeVisible();
  await open();
  const options = page.getByLabel("Casting source").locator("option");
  await expect(options.filter({hasText: "Pact Magic"})).toHaveCount(0);
  await expect(options.filter({hasText: "Level 3 slot"})).toHaveCount(1);
});

test("a bonded weapon hit offers optional Prone and a separate Divine Smite", async ({ page, request }) => {
  const base = "/api/rooms/eldritch";
  for (let attempt = 0; attempt < 6; attempt++) {
    const attack = await request.post(base + "/sheet/player-1/rolls/attack?playerKey=player-1&attackId=blade");
    const { roll } = await attack.json();
    const result = await request.post(base + "/rolls/" + roll.id + "/resolve?playerKey=dm&targetSheetId=player-2");
    expect(result.ok()).toBeTruthy();
    if ((await result.json()).prompt) break;
  }
  await page.goto("/eldritch/player=player-1/sheet");
  const prompt = page.locator(".resolution-prompt-card");
  await expect(prompt).toContainText("Eldritch Smite");
  await prompt.getByRole("button", { name: "Damage + Prone" }).click();
  await expect(prompt.getByRole("button", { name: /Free cast/ })).toBeVisible();
  const resolved = page.waitForResponse(r => new URL(r.url()).pathname.endsWith("/respond"));
  await prompt.getByRole("button", { name: /Free cast/ }).click();
  const { resolution } = await (await resolved).json();
  expect(resolution.outcome).toMatch(/Eldritch Smite.*Divine Smite/);
  expect(resolution.targetConditions).toContain("prone");
});
