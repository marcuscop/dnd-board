import { expect, test } from "@playwright/test";

test("select the wearer by card, approve the modification and transfer the pair", async ({page, context, request}) => {
  const base = "/api/rooms/footwear";
  const actor = base + "/sheet/player-1";
  expect((await request.post(actor + "/inventory?playerKey=dm", {
    data:{action:"grant", item:"cobblersTools"}
  })).ok()).toBeTruthy();
  await request.post(base + "/action-policy?playerKey=dm&policy=adjudication");
  const dm = await context.newPage();
  await dm.goto("/footwear/player=dm/sheet");
  await page.goto("/footwear/player=player-1/sheet");
  await page.getByLabel("Search actions for Rose").fill("modify footwear");
  const quick = page.getByRole("dialog", {name:"Quick action for Rose"});
  await quick.getByRole("option", {name:/^Utilize · Cobbler/}).click();
  const send = quick.getByRole("button", {name:/Send to DM · Modify footwear/});
  await expect(send).toBeDisabled();
  await page.getByRole("button", {name:"Target Guard"}).click();
  await expect(quick.getByRole("combobox", {name:"Wearer"})).toHaveValue("player-2");
  await quick.getByLabel("Public footwear name").fill("Red boots");
  await quick.getByLabel(/Confirm access/).check();
  await send.click();
  const review = dm.getByRole("article", {name:"Pending action"});
  await expect(review).toContainText("Red boots · Worn by Guard");
  await review.getByRole("button", {name:"Approve"}).click();
  await expect(review).toHaveCount(0);
  await expect(dm.getByText("Red boots · Acrobatics Advantage", {exact:true})).toBeVisible();
  await dm.getByRole("button", {name:"Open Guard"}).click();
  await dm.getByRole("button", {name:"Take off footwear"}).click();
  await expect(dm.getByText("Unworn footwear · Red boots")).toBeVisible();
  await expect(page.getByText("Red boots · Acrobatics Advantage", {exact:true})).toHaveCount(0);
  await dm.getByLabel("New wearer").selectOption("player-2");
  await dm.getByRole("button", {name:"Equip footwear"}).click();
  await expect(dm.getByText("Modified footwear · Red boots")).toBeVisible();
  await dm.getByLabel("New wearer").selectOption("player-1");
  await dm.getByRole("button", {name:"Transfer footwear"}).click();
  await expect(dm.getByLabel("New wearer")).toHaveCount(0);
  const check = actor + "/rolls/ability-check?playerKey=player-1&ability=dexterity&skill=acrobatics";
  const first = await (await request.post(check)).json();
  expect(first.roll.label).toContain("Modified footwear");
  expect(first.roll.dice).toHaveLength(2);
  await expect(page.getByText("Red boots · Acrobatics Advantage", {exact:true})).toHaveCount(0);
  expect((await (await request.post(check)).json()).roll.dice).toHaveLength(1);
});

test("modify an unworn pair and equip it later", async ({page, context, request}) => {
  const actor = "/api/rooms/unworn/sheet/player-1";
  expect((await request.post(actor + "/inventory?playerKey=dm", {
    data: {action:"grant", item:"cobblersTools"}
  })).ok()).toBeTruthy();
  await page.goto("/unworn/player=player-1/sheet");
  await page.getByLabel("Search actions for Rose").fill("modify footwear");
  const quick = page.getByRole("dialog", {name:"Quick action for Rose"});
  await quick.getByRole("option", {name:/^Utilize · Cobbler/}).click();
  await quick.getByLabel("Wearer").selectOption("@unworn");
  await expect(page.getByRole("button", {name:"Target Guard"})).toHaveCount(0);
  await quick.getByLabel("Public footwear name").fill("Blue boots");
  await quick.getByLabel(/Confirm access/).check();
  await quick.getByRole("button", {name:/Modify footwear/}).click();
  await expect(quick).toHaveCount(0);
  await page.getByRole("button", {name:"Open Rose"}).click();
  await expect(page.getByText("Unworn footwear · Blue boots")).toBeVisible();
  await expect(page.getByRole("button", {name:"Equip footwear"})).toHaveCount(0);
  const dm = await context.newPage();
  await dm.goto("/unworn/player=dm/sheet");
  await dm.getByRole("button", {name:"Open Rose"}).click();
  await dm.getByLabel("New wearer").selectOption("player-2");
  await dm.getByRole("button", {name:"Equip footwear"}).click();
  await expect(page.getByText("Unworn footwear · Blue boots")).toHaveCount(0);
  await expect(page.getByText("Blue boots · Acrobatics Advantage", {exact:true})).toBeVisible();
});

test("a board deletion cannot strand a pending wearer decision", async ({page, request}) => {
  const base = "/api/rooms/pending-pair";
  const actor = base + "/sheet/player-1";
  const npc = (await (await request.post(base + "/npcs?playerKey=dm", {data:{name:"Scout"}})).json()).id;
  expect((await request.post(base + "/interactions/trade?playerKey=dm",
    {data:{npc, opened:true}})).ok()).toBeTruthy();
  expect((await request.post(actor + "/inventory?playerKey=dm",
    {data:{action:"grant", item:"cobblersTools"}})).ok()).toBeTruthy();
  const {sheet} = await (await request.get(actor + "?playerKey=dm")).json();
  const item = sheet.equipment.find((gear: {definitionId?:string}) => gear.definitionId === "cobblersTools").id;
  const attempt = await request.post(actor + "/rolls/ability-check", {params:{
    playerKey:"player-1", tool:"cobblersTools", task:0, ability:"dexterity", confirmed:true,
    item, wearer:npc, subject:"Boots"
  }});
  const {prompt} = await attempt.json();
  let remove!: () => void;
  let join: (() => void) | undefined;
  let releaseClear: (() => void) | undefined;
  await page.routeWebSocket("**/ws", socket => {
    const server = socket.connectToServer();
    socket.onMessage(message => {
      const type = JSON.parse(message.toString()).type;
      if (type === "join_room") {
        join = () => server.send(message);
        remove = () => server.send(JSON.stringify({type:"delete_token", tokenId:npc}));
      }
      else if (type === "clear_scene") releaseClear = () => server.send(message);
      else server.send(message);
    });
  });
  await page.goto("/pending-pair/player=dm");
  await expect(page.locator(".resolution-prompt-card")).toContainText("Lucky");
  await expect.poll(() => !!join).toBe(true);
  // HTTP can show Lucky before the board socket has joined. Wait for the server's room snapshot.
  join!();
  await expect(page.locator(".status").filter({hasText:/^connected ·/})).toBeVisible();
  remove();
  await expect(page.locator(".board-deletion-error")).toContainText("Finish the pending decision");
  expect((await request.post(base + "/resolution-prompts/" + prompt.id + "/respond?playerKey=player-1&use=false")).ok()).toBeTruthy();
  await page.locator(".board-deletion-error").getByRole("button", {name:"Dismiss"}).click();
  await expect(page.locator(".board-deletion-error")).toHaveCount(0);
  expect((await request.get(base + "/sheet/" + npc + "?playerKey=dm")).ok()).toBeTruthy();
  const scout = page.locator(".token-list li").filter({hasText:"Scout"});
  await expect(scout).toHaveClass(/in-scene/);
  await page.getByRole("button", {name:"Clear Scene"}).click();
  await expect.poll(() => !!releaseClear).toBe(true);
  await expect(scout).toHaveClass(/in-scene/);
  releaseClear!();
  await expect(scout).not.toHaveClass(/in-scene/);
});
