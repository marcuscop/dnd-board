import { useState } from "react";
import type { CharacterSheet } from "../types";

type Props = {
  sheet: CharacterSheet;
  party: CharacterSheet[];
  roomId: string;
  playerKey: string;
  isDm: boolean;
  turnId?: string;
  reload: () => Promise<void>;
};

export function Inventory({ sheet, party, roomId, playerKey, isDm, turnId, reload }: Props) {
  const [target, setTarget] = useState("");
  const [coins, setCoins] = useState("");
  const [stockId, setStockId] = useState("");
  const [count, setCount] = useState("1");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const stock = sheet.stock ?? [];
  const product = stock.find(entry => entry.id === stockId) ?? stock[0];
  const amount = product?.use === "consume" ? Number(count) : 1;
  const held = sheet.equipment.filter(item => item.inventoryManaged);
  const others = party.filter(other => other.id !== sheet.id);
  const trading = !turnId;
  const validCoins = coins !== "" && Number.isSafeInteger(Number(coins)) && Number(coins) >= 0;
  async function send(action: string, item?: string, quantity = 1) {
    setBusy(true);
    setMessage("");
    try {
      const url = `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/inventory?${new URLSearchParams({ playerKey })}`;
      const response = await fetch(url, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action, item, quantity, target, turnId })
      });
      const data = await response.json();
      if (!response.ok) {
        setMessage(typeof data.detail === "string" ? data.detail : "Check the amount and recipient.");
        return;
      }
      setMessage(data.summary);
      if (action === "set" || action === "pay") setCoins("");
      await reload();
    } catch {
      setMessage("Connection interrupted. Refresh the sheet before retrying.");
    } finally {
      setBusy(false);
    }
  }

  return <section className="sheet-panel inventory">
    <h2>Inventory</h2>
    <div className="purse-list">
      <span>{sheet.purse.gold} GP</span><span>{sheet.purse.silver} SP</span><span>{sheet.purse.copper} CP</span>
    </div>
    <fieldset disabled={busy}>
      <div>
        <strong>Merchant · {sheet.merchantOpen ? "Open" : "Closed"}</strong>
        {isDm && <button onClick={() => send(sheet.merchantOpen ? "close" : "open")}>
          {sheet.merchantOpen ? "Close merchant" : "Open merchant"}
        </button>}
      </div>
      {turnId && <small>Trading resumes after the encounter.</small>}
      {(isDm || sheet.merchantOpen) && product && <div>
        <select aria-label="Merchant stock" value={product.id} onChange={e => setStockId(e.target.value)}>
          {stock.map(s => <option key={s.id} value={s.id}>{s.name} · {s.price} each</option>)}
        </select>
        {product.use === "consume" && <input type="number" min={1} aria-label="Purchase quantity" value={count} onChange={e => setCount(e.target.value)} />}
        {sheet.merchantOpen && <button disabled={!trading || amount < 1} onClick={() => send("buy", product.id, amount)}>Buy</button>}
        {isDm && <button disabled={amount < 1} onClick={() => send("grant", product.id, amount)}>Grant item</button>}
      </div>}
      <div>
        <select aria-label="Recipient" value={target} onChange={e => setTarget(e.target.value)}>
          <option value="">Choose recipient</option>
          {others.map(other => <option key={other.id} value={other.id}>{other.name}</option>)}
        </select>
        <input aria-label="Amount in CP" placeholder="CP" type="number" min={0} value={coins} onChange={e => setCoins(e.target.value)} />
        <button disabled={!trading || !target || !validCoins || !Number(coins)} onClick={() => send("pay", undefined, Number(coins))}>Pay CP</button>
        {isDm && <button disabled={!validCoins} onClick={() => send("set", undefined, Number(coins))}>Set purse (CP)</button>}
      </div>
      <small>100 CP = 10 SP = 1 GP. Change is automatic.</small>
      {held.map(item => {
        const use = stock.find(s => s.id === item.definitionId)?.use;
        return <div key={item.id}>
          <strong>{item.name} {item.quantity > 1 && "× " + item.quantity} {item.charges != null && "· " + item.charges + " uses"}</strong>
          <button disabled={!target || item.equipped || !trading} onClick={() => send("give", item.id)}>Give one</button>
          {use === "consume" && <button disabled={!trading} onClick={() => send("use", item.id)}>Eat one</button>}
          {use === "stabilize" && <button disabled={!target || !item.charges} onClick={() => send("use", item.id)}>Stabilize (action)</button>}
        </div>;
      })}
      {held.length > 0 && <small>Choose a recipient to give items or provide first aid. Unequip gear before handing it over.</small>}
    </fieldset>
    <output aria-live="polite">{message}</output>
  </section>;
}
