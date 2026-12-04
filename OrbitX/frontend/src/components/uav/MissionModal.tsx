import { useState, type FormEvent } from "react";
import { Plane, Plus, X } from "lucide-react";
import { fallbackClusters as clusterData } from "../../services/data";
import type { Mission } from "../../types";

export function MissionModal({ onClose, onCreate, initialTarget }: { onClose: () => void; onCreate: (mission: Mission) => void; initialTarget?: string }) {
  const [name, setName] = useState("");
  const [target, setTarget] = useState(initialTarget || "Tizi Ouzou · CL-028");
  const [asset, setAsset] = useState("Atlas-Recon-X1");
  const [objective, setObjective] = useState("Visual perimeter check");
  const [planned, setPlanned] = useState("Today, 15:00");

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onCreate({ id: "MSN-" + String(15 + Math.floor(Math.random() * 84)).padStart(3, "0"), name: name.trim() || "Priority area reconnaissance", target, asset, planned, status: "Pending", objective });
  }

  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section className="mission-modal" role="dialog" aria-modal="true" aria-labelledby="mission-modal-title">
        <div className="modal-header"><div><span className="section-eyebrow">OPERATIONS · SIMULATED</span><h2 id="mission-modal-title">Create reconnaissance mission</h2><p>Plan a follow-up for an area that needs closer review.</p></div><button className="icon-button" onClick={onClose} aria-label="Close dialog"><X size={18} /></button></div>
        <form onSubmit={submit} className="mission-form">
          <label>Mission name<input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Eastern ridge check" /></label>
          <div className="form-row"><label>Target candidate<select value={target} onChange={(e) => setTarget(e.target.value)}>{clusterData.map((cluster) => <option key={cluster.id}>{cluster.region} · {cluster.id}</option>)}</select></label><label>Simulation profile<select value={asset} onChange={(e) => setAsset(e.target.value)}><option>Atlas-Recon-X1</option><option>Unassigned</option></select></label></div>
          <div className="form-row"><label>Objective<select value={objective} onChange={(e) => setObjective(e.target.value)}><option>Visual perimeter check</option><option>Assess access and smoke direction</option><option>Confirm repeat observations</option></select></label><label>Planned time<input value={planned} onChange={(e) => setPlanned(e.target.value)} /></label></div>
          <div className="sim-notice"><Plane size={16} /><span><strong>Planning record only</strong> Feasibility assessment is required before simulated route generation. This does not dispatch or control an aircraft.</span></div>
          <div className="modal-footer"><button type="button" className="secondary-button" onClick={onClose}>Cancel</button><button type="submit" className="primary-button"><Plus size={16} />Add planning record</button></div>
        </form>
      </section>
    </div>
  );
}
