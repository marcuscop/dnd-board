import type { Page } from "@playwright/test";

export async function holdRoomState(page: Page, base: string) {
  // Let the sheet arrive before either channel supplies the encounter turn.
  let releaseRoom!: () => void;
  const ready = new Promise<void>(resolve => { releaseRoom = resolve; });
  await page.route("**" + base + "/state", async route => {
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
  return releaseRoom;
}
