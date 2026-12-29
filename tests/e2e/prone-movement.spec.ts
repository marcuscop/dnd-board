import { expect, test } from "@playwright/test";

test("quick movement and sheet corrections use the same turn allowance", async ({ page, request }) => {
  const base = "/api/rooms/crawl";
  expect((await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  })).ok()).toBeTruthy();
  await page.goto("/crawl/player=player-1/sheet");
  const dialog = page.getByRole("dialog", { name: "Quick action for Rose" });
  async function pick(name: string) {
    await page.getByLabel("Search actions for Rose").fill(name);
    await dialog.getByRole("option", { name: new RegExp("^" + name) }).click();
  }
  async function record(name: string) {
    const sent = page.waitForResponse(r => r.url().includes("/travel"));
    await dialog.getByRole("button", { name, exact: true }).click();
    expect((await sent).ok()).toBeTruthy();
    await expect(dialog).toHaveCount(0);
  }
  await pick("Drop Prone");
  await record("Drop Prone");
  await pick("Crawl");
  await dialog.getByLabel("Difficult Terrain applies").check();
  await expect(dialog).toContainText("Cost 15 ft");
  await record("Crawl");
  await page.reload();
  await pick("Stand Up");
  await expect(dialog).toContainText("15 ft spent · 15 ft left");
  await record("Stand Up");
  await pick("Move");
  await expect(dialog).toContainText("Not enough movement left");
  await page.goto("/crawl/player=dm/sheet");
  await page.getByRole("button", { name: "Open Rose" }).click();
  const movement = page.getByRole("region", { name: "Movement", exact: true });
  await movement.getByLabel("Movement choice").selectOption("correct");
  await movement.getByLabel("Total movement spent").fill("20");
  await movement.getByRole("button", { name: "Correct movement spent" }).click();
  await expect(movement).toContainText("20 ft spent · 10 ft left");
  await movement.getByRole("button", { name: "Dash", exact: true }).click();
  await expect(movement).toContainText("20 ft spent · 40 ft left");
  await movement.getByLabel("Movement choice").selectOption("crawl");
  await movement.getByLabel("Difficult Terrain applies").check();
  await expect(movement).toContainText("Up to 13 ft on this route · Turn allowance 30 ft + 30 ft from Dash");
  await expect(movement).toContainText("Cost 15 ft · 25 ft left after travel");
});

test("a movement proposal waits for DM approval before further travel", async ({ page, request }) => {
  const base = "/api/rooms/travel-review";
  expect((await request.post(base + "/encounter?playerKey=dm", {
    data: [1, 2].map(i => ({ participantId: "player-" + i, initiative: 20 - i }))
  })).ok()).toBeTruthy();
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=approval")).ok()).toBeTruthy();
  await page.goto("/travel-review/player=player-1/sheet");
  await page.getByRole("button", { name: "Open Rose" }).click();
  const movement = page.getByRole("region", { name: "Movement", exact: true });
  const send = movement.getByRole("button", { name: "Send to DM" });
  const pending = page.waitForResponse(r => r.url().includes("/travel?"));
  await send.click();
  const proposal = (await (await pending).json()).proposal;
  await expect(send).toBeDisabled();
  expect((await request.post(base + "/proposals/" + proposal.id + "/approve?playerKey=dm", { data: {} })).ok()).toBeTruthy();
  await expect(movement).toContainText("5 ft spent · 25 ft left");
  await expect(send).toBeEnabled();
});
