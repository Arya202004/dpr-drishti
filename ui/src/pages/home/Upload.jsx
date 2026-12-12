/**
 * @module   pages/home/Upload
 * @layer    ui
 * @stability stable
 *
 * Upload card: two drop zones (DPR required, technical schedules recommended) with drag states and file
 * chips, each followed by that section's "Recent analyses". Keyboard: zones are buttons (Enter/Space opens
 * the file picker).
 *
 * Props: dprFiles, schedFiles, setDprFiles, setSchedFiles, onAnalyse(), onSample(), disabled.
 */
import { useRef, useState } from "react";
import { Button, Card, Chip, Icon } from "../../app/ui";
import RecentAnalyses from "../../app/RecentAnalyses";

/** Drop zone. @param {{label:string, accept?:string, onFiles:(f:File[])=>void, hint?:string}} props */
export function DropZone({ label, accept, onFiles, hint = "PDF · DOCX · XLSX · PPTX — drag & drop or click", id }) {
  const [hov, setHov] = useState(false); const ref = useRef(null);
  return <>
    <button type="button" id={id} className={"drop" + (hov ? " hov" : "")} onClick={() => ref.current.click()}
      onDragOver={e => { e.preventDefault(); setHov(true); }} onDragLeave={() => setHov(false)}
      onDrop={e => { e.preventDefault(); setHov(false); onFiles([...e.dataTransfer.files]); }}>
      <Icon name="upload" size={28} /><b>{label}</b><span className="tiny">{hint}</span>
    </button>
    <input ref={ref} type="file" hidden multiple accept={accept} onChange={e => { onFiles([...e.target.files]); e.target.value = ""; }} aria-label={label} />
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
        <DropZone id="drop-sched" accept=".xlsx,.xlsm,.pdf,.docx,.csv" label="Drop the technical schedules here, or click to browse" onFiles={f => setSchedFiles(x => [...x, ...f])} />
        <Chips files={schedFiles} set={setSchedFiles} /><RecentAnalyses kind="schedules" /></div>
    </div>
    <div className="row" style={{ marginTop: 20 }}>
      <Button icon="scan" disabled={!dprFiles.length || disabled} onClick={onAnalyse}>Analyse DPR</Button>
      <Button variant="signal" icon="sparkles" disabled={disabled} onClick={onSample} data-tour="sample">Try a sample DPR</Button>
      <span className="tiny muted"><Icon name="shield" size={14} /> Verified against the IRC / MoRTH baseline; the officer always decides.</span>
    </div>
    <p className="tiny muted" style={{ marginTop: 10 }}>The technical schedules are the anchor: drawings, reports, BOQ and alignment data are added next in the Library and cross-validated against them.</p>
  </Card>;
}
