import { expect, test } from "@playwright/test";

test("the DM rules on a thrown object and a table leg from the sheet", async ({page, context}) => {
  const dm = await context.newPage();
  await dm.goto("/improvised/player=dm/sheet");
  await page.goto("/improvised/player=player-1/sheet");
  await page.getByLabel("Search actions for Rose").fill("improvised");
  const quick = page.getByRole("dialog", {name:"Quick action for Rose"});
  await quick.getByRole("option", {name:/Improvised weapon/}).click();
  await quick.getByLabel("Object or misused weapon").fill("Stone");
  await quick.getByLabel("Use object").selectOption("throw");
  await page.getByRole("button", {name:"Target Guard"}).click();
  await quick.getByRole("button", {name:"Send for DM ruling"}).click();
  const review = dm.getByRole("article", {name:"Pending action"});
  const choice = review.getByLabel("Improvised ruling");
  const feet = review.getByLabel("Object distance (ft)");
  const approve = review.getByRole("button", {name:"Approve"});
  await expect(review).toContainText("Stone");
  await choice.selectOption("bludgeoning");
  await feet.fill("61");
  await expect(review).toContainText("Out of range");
  await expect(approve).toBeDisabled();
  await expect(review).toBeVisible();
  await feet.fill("60");
  await expect(review).toContainText("Long range Disadvantage");
  const response = dm.waitForResponse(r => r.url().endsWith("/approve?playerKey=dm"));
  await approve.click();
  expect((await (await response).json()).roll.disadvantageSources).toEqual(["longRange"]);
  await expect(review).toHaveCount(0);
  await page.getByRole("button", {name:"Open Rose"}).click();
  await page.getByRole("button", {name:"Improvised weapon…"}).click();
  await page.getByLabel("Object or misused weapon").fill("Table leg");
  await page.locator(".quick-targets").getByRole("button", {name:"Guard"}).click();
  await page.getByRole("button", {name:"Send for DM ruling"}).click();
  await expect(review).toContainText("Table leg");
  await choice.selectOption("club-strength");
  await feet.fill("5");
  const second = dm.waitForResponse(r => r.url().endsWith("/approve?playerKey=dm"));
  await approve.click();
  expect((await (await second).json()).roll.sourceLabel).toContain("Table leg as Club");
  await expect(review).toHaveCount(0);
});

for (const ready of [true, false]) {
  test(ready ? "readied improvised throw" : "improvised melee reaction before departure", async ({page, request}) => {
    const room = ready ? "object-ready" : "object-exit";
    const base = "/api/rooms/" + room;
    const start = await request.post(base + "/encounter?playerKey=dm", {
      data: [1, 2].map(i => ({participantId:"player-" + i, initiative:20 - i}))
    });
    const {turnId} = (await start.json()).encounter;
    if (ready) {
      expect((await request.post(base + "/sheet/player-1/ready", {params:{playerKey:"player-1", turnId},
        data:{response:"attack", trigger:"The bell rings", perceivable:true}})).ok()).toBeTruthy();
      expect((await request.post(base + "/encounter/advance", {params:{playerKey:"dm", turnId}})).ok()).toBeTruthy();
    }
    await page.goto("/" + room + "/player=dm/sheet");
    if (ready) {
      await page.getByLabel("Search actions for Rose").fill("Use readied Attack");
      await page.getByRole("option", {name:/Use readied Attack/}).click();
      await page.getByRole("button", {name:"Target Guard"}).click();
    } else {
      await page.getByRole("button", {name:"Open Rose"}).click();
      await page.getByText("Check Opportunity Attack").click();
      await page.getByLabel("Movement source").selectOption("own");
      await page.getByLabel("Leaving reach?").selectOption("true");
      await page.getByLabel("Attacker sees mover?").selectOption("true");
      await page.getByRole("button", {name:"Check departure"}).click();
      await page.getByLabel("Reactor").selectOption("player-2");
    }
    await page.getByRole("combobox", {name:"Attack", exact:true}).selectOption("improvised");
    await page.getByLabel("Object or misused weapon").fill("Stone");
    if (ready) await page.getByLabel("Use object").selectOption("throw");
    await page.getByLabel("Improvised ruling").selectOption("bludgeoning");
    await page.getByLabel("Object distance (ft)").fill(ready ? "30" : "5");
    if (ready) {
      await page.getByLabel("Target is eligible").check();
      await page.getByLabel("This trigger just finished.").check();
    } else await page.getByLabel(/Guard chooses to react/).check();
    await page.getByRole("button", {name:"Spend Reaction and attack"}).click();
    await expect(page.getByLabel("Improvised ruling")).toHaveCount(0);
    if (!ready) await page.getByRole("button", {name:"Back to sheets"}).click();
    await expect(page.locator(".roll-card").filter({hasText:"Stone"}).first()).toBeVisible();
  });
}
