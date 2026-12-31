import { expect, test } from "@playwright/test";

test("move a held creature from Quick Search with a size preview", async ({page, request}) => {
  const base = "/api/rooms/held-move";
  await page.goto("/held-move/player=dm/sheet");
  await page.getByRole("button", {name:"Open Scout"}).click();
  const actions = page.getByRole("group", {name:"Unarmed strike options"});
  await actions.getByLabel("Unarmed strike target").selectOption({label:"Marina"});
  await actions.getByRole("button", {name:"Grapple", exact:true}).click();
  await page.getByRole("button", {name:"Fail without rolling"}).click();
  await expect(actions).toContainText("Holding Marina");
  expect((await request.post(base + "/encounter?playerKey=dm", {
    data: [1,2].map(i => ({participantId:"player-" + i, initiative:20-i}))
  })).ok()).toBeTruthy();
  await page.goto("/held-move/player=player-1/sheet");
  await page.getByLabel("Search actions for Scout").fill("dragging");
  const quick = page.getByRole("dialog", {name:"Quick action for Scout"});
  await quick.getByRole("option", {name:/^Move\b/}).click();
  await quick.getByLabel("Move Marina with me").check();
  const submit = quick.getByRole("button", {name:"Move", exact:true});
  await expect(submit).toBeDisabled();
  await quick.getByLabel("Grappler size").selectOption("medium");
  await quick.getByLabel("Marina size").selectOption("tiny");
  await expect(quick).toContainText("Cost 5 ft");
  await quick.getByLabel("Marina size").selectOption("small");
  await quick.getByLabel("Difficult Terrain applies").check();
  await expect(quick).toContainText("Cost 15 ft");
  const result = page.waitForResponse(r => r.url().includes("/travel?"));
  await submit.click();
  expect((await (await result).json()).movementSpent).toBe(15);
  await page.reload();
  await page.getByRole("button", {name:"Open Scout"}).click();
  await expect(page.getByText(/Track movement · 15 ft spent/)).toBeVisible();
});
