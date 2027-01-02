import { expect, test } from "@playwright/test";

test("dismiss a newer casting from the sheet and the surviving one from Quick Search", async ({page, request}) => {
  const base = "/api/rooms/descent-sources";
  const start = await request.post(base + "/encounter?playerKey=dm", {data: [
    {participantId:"player-1", initiative:20}, {participantId:"player-2", initiative:10}
  ]});
  let {encounter} = await start.json();
  async function cast(other: string) {
    const response = await request.post(base + "/sheet/player-1/spells/featherFall/rolls/effect", {params:{
      playerKey:"player-1", turnId:encounter.turnId, spellSlotLevel:1, triggerId:other, confirmed:true,
      targets:JSON.stringify(["player-1", other])
    }});
    expect(response.ok()).toBeTruthy();
  }
  await cast("player-2");
  for (let i = 0; i < 2; i++) {
    const next = await request.post(base + "/encounter/advance?playerKey=dm&turnId=" + encounter.turnId);
    ({encounter} = await next.json());
  }
  await cast("player-3");
  await request.post(base + "/action-policy?playerKey=dm&policy=approval");
  await page.goto("/descent-sources/player=player-1/sheet");
  await page.getByRole("button", {name:"Open Merlin"}).click();
  const rows = page.locator(".spell-row").filter({hasText:"Dismiss Feather Fall"});
  await expect(rows).toHaveCount(2);
  await rows.filter({hasText:"Grunt 2"}).getByRole("button", {name:/Dismiss Feather Fall/}).click();
  const quick = page.getByRole("dialog", {name:"Quick action for Merlin"});
  await expect(quick).toContainText("10 rounds left");
  await quick.getByRole("button", {name:"Dismiss casting"}).click();
  await expect(rows).toHaveCount(1);
  await expect(rows).toContainText("9 rounds left");
  // Let the sheet arrive before either channel supplies the encounter turn.
  let releaseRoom!: () => void;
  const ready = new Promise<void>(resolve => { releaseRoom = resolve; });
  await page.route("**/api/rooms/descent-sources/state", async route => {
    await ready;
    await route.continue();
  });
  await page.routeWebSocket("**/ws", socket => {
    const server = socket.connectToServer();
    server.onMessage(async message => {
      await ready;
      socket.send(message);
    });
  });
  await page.reload();
  await page.getByLabel("Search actions for Merlin").fill("dismiss feather fall");
  await quick.getByRole("option", {name:/Dismiss Feather Fall/}).click();
  await expect(quick).toContainText("Grunt 1");
  await expect(quick.getByRole("button", {name:"Dismiss casting"})).toBeDisabled();
  releaseRoom();
  await expect(quick.getByText("Loading the current turn…")).toHaveCount(0);
  await quick.getByRole("button", {name:"Dismiss casting"}).click();
  await expect(quick).toHaveCount(0);
  const state = await (await request.get(base + "/sheet?playerKey=dm")).json();
  expect(state.proposals).toEqual([]);
  for (const sheet of state.sheets) expect(sheet.descent).toBeUndefined();
});

test("paid manual castings appear independently without reloading", async ({page, request}) => {
  await page.goto("/descent-manual/player=player-1/sheet");
  await page.getByRole("button", {name:"Open Merlin"}).click();
  const rows = page.locator(".spell-row").filter({hasText:"Dismiss Feather Fall"});
  for (const count of [1, 2]) {
    const result = await request.post("/api/rooms/descent-manual/sheet/player-1/spells/featherFall/rolls/effect",
      {params:{playerKey:"player-1", spellSlotLevel:1}});
    expect(result.ok()).toBeTruthy();
    await expect(rows).toHaveCount(count);
  }
  await rows.first().getByRole("button", {name:/Dismiss Feather Fall/}).click();
  await page.getByRole("button", {name:"Dismiss casting"}).click();
  await expect(rows).toHaveCount(1);
});
