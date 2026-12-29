import { expect, test } from "@playwright/test";

test("a Prone target requires a fresh DM distance ruling from the quick bar", async ({ page, request }) => {
  const path = "/api/rooms/prone/sheet/player-2/conditions/prone?playerKey=dm&active=true";
  expect((await request.post(path)).ok()).toBeTruthy();
  await page.goto("/prone/player=dm/sheet");
  await page.getByLabel("Search actions for Rose").fill("Blade");
  const dialog = page.getByRole("dialog", { name: "Quick action for Rose" });
  await dialog.getByRole("option", { name: /^Blade/ }).first().click();
  await page.getByRole("button", { name: "Target Guard" }).click();
  await dialog.getByRole("button", { name: /Confirm action/ }).click();
  const action = page.getByRole("article", { name: "Pending action" });
  const approve = action.getByRole("button", { name: "Approve" });
  await expect(action).toContainText("Prone grants Advantage");
  await expect(approve).toBeDisabled();
  const close = action.getByLabel("Within five feet?");
  await close.selectOption("No");
  const guard = action.getByRole("button", { name: "Guard" });
  await guard.click();
  await guard.click();
  await expect(close).toHaveValue("");
  await close.selectOption("Yes");
  const response = page.waitForResponse(r => r.url().includes("/approve"));
  await approve.click();
  expect((await response).ok()).toBeTruthy();
  await expect(action).toHaveCount(0);
});
