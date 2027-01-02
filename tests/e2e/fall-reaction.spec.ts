import { holdRoomState } from "./room-loading";
import { expect, test } from "@playwright/test";

test("a visible trigger is independent from recipients through DM review", async ({page, browser, request}) => {
  const base = "/api/rooms/fall-reaction";
  expect((await request.post(base + "/encounter?playerKey=dm", {data: [
    {participantId:"player-1", initiative:10}, {participantId:"player-2", initiative:20}
  ]})).ok()).toBeTruthy();
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=adjudication")).ok()).toBeTruthy();
  const dm = await browser.newPage();
  await dm.goto("/fall-reaction/player=dm/sheet");
  const releaseRoom = await holdRoomState(page, base);
  await page.goto("/fall-reaction/player=player-1/sheet");
  await page.getByLabel("Search actions for Merlin").fill("feather fall");
  const quick = page.getByRole("dialog", {name:"Quick action for Merlin"});
  await quick.getByRole("option", {name:/Feather Fall/}).first().click();
  await quick.getByLabel("Who just fell?").selectOption("player-2");
  const send = quick.getByRole("button", {name:"Send to DM"});
  const confirm = quick.getByLabel(/I confirm the casting requirements/);
  await page.getByRole("button", {name:"Target Grunt 2"}).click();
  await expect(send).toBeDisabled();
  await expect(confirm).toBeDisabled();
  releaseRoom();
  await confirm.check();
  await page.getByRole("button", {name:"Target Merlin"}).click();
  await expect(confirm).not.toBeChecked();
  await confirm.check();
  await send.click();
  const action = dm.getByRole("article", {name:"Pending action"});
  await expect(action).toContainText("Grunt 1 in sight");
  await expect(action).toContainText("Recipients · 2/5");
  await action.getByRole("button", {name:/Merlin/, pressed:true}).click();
  await expect(action).toContainText("Recipients · 1/5");
  await action.getByRole("button", {name:"Approve"}).click();
  await expect(action).toHaveCount(0);
  const state = await (await request.get(base + "/sheet?playerKey=dm")).json();
  expect(state.sheets.filter((s: {descent?: unknown}) => s.descent).map((s: {name:string}) => s.name)).toEqual(["Grunt 2"]);
});
