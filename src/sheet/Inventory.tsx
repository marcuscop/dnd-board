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
  const [giving, setGiving] = useState("");
  const [recipient, setRecipient] = useState("");
  const [units, setUnits] = useState("1");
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
  async function send(action: string, item?: string, quantity = 1, objectName?: string, revision?: string) {
    setBusy(true);
    setMessage("");
    try {
      const url = `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/inventory?${new URLSearchParams({ playerKey })}`;
      const response = await fetch(url, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action, item, quantity, objectName, revision, target: action === "give" ? recipient : target, turnId })
      });
      const data = await response.json();
      if (!response.ok) {
        setMessage(typeof data.detail === "string" ? data.detail : "Check the amount and recipient.");
        return;
      }
      setMessage(data.summary);
      if (action === "give") setGiving("");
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
      {turnId && <small>Trading resumes after the encounter.</small>}
      {isDm && product && <details><summary>DM · Grant equipment</summary><div>
        <select aria-label="Equipment to grant" value={product.id} onChange={e => setStockId(e.target.value)}>
          {stock.map(s => <option key={s.id} value={s.id}>{s.name} · {s.price ? `${s.price} each` : "DM grant only"}</option>)}
        </select>
        {product.use === "consume" && <input type="number" min={1} aria-label="Grant quantity" value={count} onChange={e => setCount(e.target.value)} />}
        <button disabled={amount < 1} onClick={() => send("grant", product.id, amount)}>Grant item</button>
      </div></details>}
      <div>
        <select aria-label="Payment or first aid recipient" value={target} onChange={e => setTarget(e.target.value)}>
          <option value="">Pay or aid…</option>
          {others.map(other => <option key={other.id} value={other.id}>{other.name}</option>)}
        </select>
        <input aria-label="Amount in CP" placeholder="CP" type="number" min={0} value={coins} onChange={e => setCoins(e.target.value)} />
        <button disabled={!trading || !target || !validCoins || !Number(coins)} onClick={() => send("pay", undefined, Number(coins))}>Pay CP</button>
        {isDm && <button disabled={!validCoins} onClick={() => send("set", undefined, Number(coins))}>Set purse (CP)</button>}
      </div>
      <small>100 CP = 10 SP = 1 GP. Change is automatic.</small>
      {held.map(item => {
        const scrap = item.scrap;
        const use = stock.find(s => s.id === item.definitionId)?.use;
        return <div key={item.id}>
          <strong>{item.name} {item.quantity > 1 && "× " + item.quantity} {item.charges != null && "· " + item.charges + " uses"}</strong>
          {scrap && <small>Falls apart in {scrap.seconds}s</small>}
          {scrap && isDm && trading && <form className="handoff" key={scrap.revision} onSubmit={e => {
            e.preventDefault();
            const seconds = Number(new FormData(e.currentTarget).get("seconds"));
            void send("elapse", item.id, seconds, undefined, scrap.revision);
          }}>
            <label>Elapsed seconds <input name="seconds" type="number" min={1} max={60} required /></label>
            <button type="submit">Advance item timer</button>
          </form>}
          <button aria-expanded={giving === item.id} onClick={() => {
            setGiving(giving === item.id ? "" : item.id);
            setRecipient("");
            setUnits("1");
            setMessage("");
          }}>{giving === item.id ? "Cancel" : "Give"}</button>
          {giving === item.id && <div className="handoff">
            {!trading ? "Finish the encounter to give items." : item.equipped ? "Set this item to Carried under Equipment first." :
              !others.length ? "Another party member is needed." : <>
              <label>Give to <select value={recipient} onChange={e => setRecipient(e.target.value)}>
                <option value="">Choose character</option>
                {others.map(other => <option key={other.id} value={other.id}>{other.name}</option>)}
              </select></label>
              {item.quantity > 1 && <label>Quantity <input type="number" min={1} max={item.quantity} value={units} onChange={e => setUnits(e.target.value)} /></label>}
              <button disabled={!recipient || !Number.isSafeInteger(Number(units)) || Number(units) < 1 || Number(units) > item.quantity}
                onClick={() => send("give", item.id, Number(units))}>Confirm gift</button>
            </>}
          </div>}
          {use === "consume" && <button disabled={!trading} onClick={() => send("use", item.id)}>Eat one</button>}
          {use === "knock" && (item.charges ? (
            <form className="handoff" onSubmit={event => {
              event.preventDefault();
              const name = new FormData(event.currentTarget).get("objectName");
              if (typeof name === "string") void send("use", item.id, 1, name);
            }}>
              <label>Visible object within 60 feet <input name="objectName" required maxLength={100} placeholder="Vault door" /></label>
              <button type="submit">Cast Knock (Magic action)</button>
              <small>Ring audible up to 300 feet. The DM releases one mundane lock, bar or jam, or suppresses Arcane Lock for 10 minutes.</small>
            </form>
          ) : <small>Cracked and unusable</small>)}
          {use === "stabilize" && <button disabled={!target || !item.charges} onClick={() => send("use", item.id)}>Stabilize (action)</button>}
        </div>;
      })}
      {held.length === 0 && <small>Items bought or granted will appear here. Starting gear is listed under Equipment.</small>}
    </fieldset>
    <output aria-live="polite">{message}</output>
  </section>;
}
