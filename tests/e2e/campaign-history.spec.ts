import { expect, test } from "@playwright/test";

test("DM correction reaches another player and remains after reload", async ({ browser }, info) => {
  const room = "history-test-" + info.repeatEachIndex;
  const dm = await browser.newPage();
  const player = await browser.newPage();
  await dm.goto("/" + room + "/player=dm/sheet");
  await player.goto("/" + room + "/player=Marina/sheet");
  await dm.getByRole("button", { name: "Open Marina" }).click();
  await dm.getByRole("button", { name: "History & HP" }).click();
  const field = dm.getByRole("spinbutton", { name: /Marina/ });
  await field.fill("1");
  await dm.getByRole("button", { name: "Correct HP" }).click();
  await expect(dm.getByRole("dialog")).toContainText("→ 1");
  await player.reload();
  await player.getByRole("button", { name: "Campaign history" }).click();
  await expect(player.getByRole("dialog")).toContainText("Marina · HP");
  await expect(player.getByRole("button", { name: "Correct HP" })).toHaveCount(0);
  await player.close();
  await dm.close();
});
