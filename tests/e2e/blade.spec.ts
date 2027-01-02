import { expect, test } from "@playwright/test";

test("conjure a weapon, change its attack and replace the bond with a touched bow", async ({ page }) => {
  async function open(key: string) {
    await page.goto(`/blade/player=${key}/sheet`);
    await page.getByRole("button", { name: "Open Rose" }).click();
  }
  await open("player-1");
  const bond = page.getByRole("group", { name: "Pact of the Blade" });
  await bond.getByLabel("Weapon to bond").selectOption("form-dagger");
  await bond.getByRole("button", { name: "Conjure Dagger" }).click();
  await expect(bond).toContainText("Bonded to Dagger");
  await expect(bond.getByRole("button", { name: /Confirm separation/ })).toHaveCount(0);
  await open("player-1");
  const options = page.getByLabel("Dagger attack option");
  await options.selectOption({ label: "Throw · Charisma · Radiant" });
  const request = page.waitForResponse(r => new URL(r.url()).pathname.endsWith("/rolls/attack"));
  await page.locator(".attack-actions").filter({ has: options }).getByRole("button", {name: "Attack", exact: true}).click();
  await page.locator(".quick-targets").getByRole("button", {name: "Guard"}).click();
  const feet = page.getByLabel("Target distance (ft)");
  await feet.fill("61");
  const confirm = page.getByRole("button", { name: /Declare action|Confirm action/ });
  await expect(confirm).toBeDisabled();
  await feet.fill("60");
  await expect(page.getByText("Long range · Disadvantage")).toBeVisible();
  await confirm.click();
  expect((await (await request).json()).roll).toMatchObject({ disadvantageSources: ["longRange"], attackAbility: "charisma", damageType: "radiant", attackRange: "ranged" });
  await bond.getByLabel("Weapon to bond").selectOption("player-1/shortbow");
  await bond.getByRole("button", { name: "Confirm touch and bond" }).click();
  await expect(bond).toContainText("Bonded to Shortbow");
  await expect(options).toHaveCount(0);
  await open("dm");
  await expect(bond).toContainText("more than 5 feet");
  await bond.getByRole("button", {name: /Confirm separation/}).click();
  await expect(bond).toContainText("No bonded weapon");
  await open("player-1");
  await expect(bond).toContainText("No bonded weapon");
  await expect(bond.getByLabel("Weapon to bond").locator("option[value='player-1/shortbow']")).toHaveCount(1);
});
