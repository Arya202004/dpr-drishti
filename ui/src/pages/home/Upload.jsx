/**
 * @module   pages/home/Upload
 * @layer    ui
 * @stability stable
 *
 * Upload card: two drop zones (DPR required, technical schedules recommended) with drag states and file
 * chips, each followed by that section's "Recent analyses". Keyboard: zones are buttons (Enter/Space opens
 * the file picker). The accepted types come from the server (app/uploads.js) and chosen files are checked in the
 * browser first, so a wrong file is explained next to the zone and never sent.
 *
 * Props: dprFiles, schedFiles, setDprFiles, setSchedFiles, onAnalyse(), onSample(), disabled.
 */
import { useRef, useState } from "react";
import { Button, Card, Chip, Icon } from "../../app/ui";
import RecentAnalyses from "../../app/RecentAnalyses";
import PrivacyLine from "../../app/PrivacyLine";
import { checkFiles, useUploadRules } from "../../app/uploads";

/**
 * Drop zone. Files are pre-checked against the server's accepted types; only valid ones reach `onFiles`.
 * @param {{label:string, slot?:"dpr"|"schedules"|"support", onFiles:(f:File[])=>void, hint?:string, disabled?:boolean, id?:string}} props
 *   `hint` defaults to "<TYPES> - drag & drop or click"; `disabled` blocks picking (read-only analyses).
 */
export function DropZone({ label, slot = "dpr", onFiles, hint, id, disabled }) {
  const [hov, setHov] = useState(false); const [errs, setErrs] = useState([]); const ref = useRef(null);
  const rules = useUploadRules(slot);
  const take = files => { const r = checkFiles(files, rules); setErrs(r.errors); if (r.ok.length) onFiles(r.ok); };
  const eid = id ? id + "-err" : undefined;
  return <>
    <button type="button" id={id} className={"drop" + (hov ? " hov" : "")} disabled={disabled} onClick={() => ref.current.click()} aria-describedby={errs.length ? eid : undefined}
      onDragOver={e => { e.preventDefault(); setHov(true); }} onDragLeave={() => setHov(false)}
      onDrop={e => { e.preventDefault(); setHov(false); if (!disabled) take([...e.dataTransfer.files]); }}>
      <Icon name="upload" size={28} /><b>{label}</b><span className="tiny">{hint || `${rules.label} — drag & drop or click`}</span>
    </button>
    <input ref={ref} type="file" hidden multiple accept={rules.accept} onChange={e => { take([...e.target.files]); e.target.value = ""; }} aria-label={label} />
    {errs.length > 0 && <div id={eid} className="drop-err small crit-text" role="alert">{errs.map(m => <div key={m}>{m}</div>)}</div>}
  </>;
}

const Chips = ({ files, set }) => <div className="row" style={{ marginTop: 10, gap: 6 }}>
  {files.map((f, i) => <Chip key={f.name + i} icon="file" onRemove={() => set(files.filter((_, j) => j !== i))} removeLabel={`Remove ${f.name}`}>{f.name}</Chip>)}</div>;

export default function Upload({ dprFiles, setDprFiles, schedFiles, setSchedFiles, onAnalyse, onSample, disabled }) {
  return <Card className="upload" data-tour="upload">
    <h2 style={{ fontSize: 19 }}><Icon name="upload" /> Upload the two main documents</h2>
    <div className="grid g2" style={{ marginTop: 12 }}>
      <div><div className="zone-title">1 · Detailed Project Report <Chip tone="accent">required</Chip></div>
        <DropZone id="drop-dpr" label="Drop the DPR here, or click to browse" onFiles={f => setDprFiles(x => [...x, ...f])} />
        <Chips files={dprFiles} set={setDprFiles} /><RecentAnalyses kind="dpr" /></div>
      <div><div className="zone-title">2 · Technical schedules <Chip>recommended</Chip></div>
        <DropZone id="drop-sched" slot="schedules" label="Drop the technical schedules here, or click to browse" onFiles={f => setSchedFiles(x => [...x, ...f])} />
        <Chips files={schedFiles} set={setSchedFiles} /><RecentAnalyses kind="schedules" /></div>
    </div>
    <div className="row" style={{ marginTop: 20 }}>
      <Button icon="scan" disabled={!dprFiles.length || disabled} onClick={onAnalyse}>Analyse DPR</Button>
      <Button variant="signal" icon="sparkles" disabled={disabled} onClick={onSample} data-tour="sample">Try a sample DPR</Button>
      <span className="tiny muted"><Icon name="shield" size={14} /> Verified against the IRC / MoRTH baseline; the officer always decides.</span>
    </div>
    <PrivacyLine />
    <p className="tiny muted" style={{ marginTop: 10 }}>The technical schedules are the anchor: drawings, reports, BOQ and alignment data are added next in the Library and cross-validated against them.</p>
  </Card>;
}
