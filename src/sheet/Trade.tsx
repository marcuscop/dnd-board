import { useEffect, useRef, useState } from "react";
import type { CharacterSheet } from "../types";
import { apiUrl } from "../api/client";

type Props = {
  npc: CharacterSheet;
  party: CharacterSheet[];
  roomId: string;
  playerKey: string;
  isDm: boolean;
  inEncounter: boolean;
  reload: () => Promise<void>;
  onExpand: (id: string) => void;
};

export function Trade({ npc, party, roomId, playerKey, isDm, inEncounter, reload, onExpand }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [buyerId, setBuyerId] = useState("");
  const [stockId, setStockId] = useState("");
  const [count, setCount] = useState("1");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const buyers = party.filter(s => isDm || s.owner === playerKey);
  const buyer = buyers.find(s => s.id === buyerId) ?? buyers[0];
  const stock = npc.stock?.filter(entry => entry.price != null) ?? [];
  const product = stock.find(s => s.id === stockId) ?? stock[0];
  const quantity = product?.use === "consume" ? Number(count) : 1;
  const inactive = (!npc.hp.current || npc.conditions.some(c =>
    ["dead", "unconscious", "incapacitated", "paralyzed", "stunned", "petrified"].includes(c)));
  const base = "/api/rooms/" + encodeURIComponent(roomId);
  const available = npc.tradeOpen && !inactive && !inEncounter;
  useEffect(() => { setMessage(""); }, [buyer?.id]);
  if (!isDm && npc.tradeOpen == null) return null;

  async function submit(buy: boolean) {
    if (buy && (!buyer || !product)) return;
    setBusy(true);
    setMessage("");
    try {
      const path = buy ? "/sheet/" + encodeURIComponent(buyer.id) + "/inventory" : "/interactions/trade";
      const body = buy ? { action: "buy", merchant: npc.id, item: product.id, quantity }
        : { npc: npc.id, opened: !npc.tradeOpen };
      const response = await fetch(apiUrl(base + path, { playerKey }), {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body)
      });
      const data = await response.json();
      if (!response.ok) {
        setMessage(typeof data.detail === "string" ? data.detail : "Check the trade details.");
        return;
      }
      setMessage(data.summary);
      await reload();
    } catch {
      setMessage("Connection interrupted. Check your inventory before retrying.");
    } finally {
      setBusy(false);
    }
  }

  return <>
    <button className="trade-launch" onClick={() => { setMessage(""); dialog.current?.showModal(); }}>
      {npc.tradeOpen == null ? "Enable trading" : "Interact · Trade"}
    </button>
    <dialog ref={dialog} className="inventory trade-dialog" aria-label={"Trade with " + npc.name}>
      <button className="trade-close" onClick={() => dialog.current?.close()}>Close</button>
      <h2>{npc.name}</h2>
      <fieldset disabled={busy}>
        {isDm && <div>
          {npc.tradeOpen == null && <small>Opening trade makes this NPC’s combat sheet visible to all players.</small>}
          <button onClick={() => submit(false)}>
            {npc.tradeOpen ? "Close trading" : "Open trading"}
          </button>
        </div>}
        {!available && <p>{inactive ? "This merchant cannot act." : inEncounter ? "Trading resumes after the encounter." : "Trading is closed."}</p>}
        {available && !buyer && <p>Choose a player character to trade.</p>}
        {available && buyer && product && <>
          <div>
            <label>Buyer <select value={buyer.id} onChange={e => setBuyerId(e.target.value)}>
              {buyers.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select></label>
            <strong>{buyer.purse.gold} GP · {buyer.purse.silver} SP · {buyer.purse.copper} CP</strong>
          </div>
          <div>
            <select aria-label="Merchant stock" value={product.id} onChange={e => setStockId(e.target.value)}>
              {stock.map(s => <option key={s.id} value={s.id}>{s.name} · {s.price} each</option>)}
            </select>
            {product.use === "consume" && <input type="number" min={1} aria-label="Purchase quantity" value={count} onChange={e => setCount(e.target.value)} />}
            <button disabled={!Number.isSafeInteger(quantity) || quantity < 1} onClick={() => submit(true)}>Buy</button>
          </div>
          <button onClick={() => { dialog.current?.close(); onExpand(buyer.id); }}>Open {buyer.name}’s inventory</button>
        </>}
      </fieldset>
      <output aria-live="polite">{message}</output>
    </dialog>
  </>;
}
