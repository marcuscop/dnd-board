import { expect, test } from "@playwright/test";

test("Patient Defense shows both costs and waits for the DM before applying the combined action", async ({page, context, request}) => {
  const base = "/api/rooms/patient-defense";
  expect((await request.post(base + "/encounter?playerKey=dm", { data: [
    { participantId: "player-1", initiative: 20 }, { participantId: "player-2", initiative: 10 }
  ] })).ok()).toBeTruthy();
  expect((await request.post(base + "/action-policy?playerKey=dm&policy=approval")).ok()).toBeTruthy();
  const dm = await context.newPage();
  await dm.goto("/patient-defense/player=dm/sheet");
  await page.goto("/patient-defense/player=player-1/sheet");
  await page.getByLabel("Search actions for Scout").fill("patient");
  const quick = page.getByRole("dialog", {name:"Quick action for Scout"});
  await expect(quick.getByRole("option", {name:/Patient Defense/})).toHaveCount(2);
  await quick.getByRole("option", {name:/Disengage .*Dodge.*2d8/}).click();
  await quick.getByRole("button", {name:"Send to DM"}).click();
  const proposal = dm.getByRole("article", {name:"Pending action"});
  await expect(proposal).toContainText("Disengage + Dodge · 1 Focus · 2d8 temporary HP");
  await proposal.getByRole("button", {name:"Approve"}).click();
  await page.getByRole("button", {name:"Open Scout"}).click();
  await expect(page.getByRole("region", {name:"Remaining uses"})).toContainText("Focus Points 9/10");
  await expect(page.getByRole("button", {name:/Patient Defense .*Disengage$/})).toBeDisabled();
  await expect(page.getByRole("region", {name:"Movement", exact:true})).toContainText("Disengaged for the rest");
});
