/**
 * @module   features/review/TabPanels
 * @layer    ui
 * @stability stable
 *
 * Renders the body of the active Review tab. Core tabs are plain imports; the visual tabs (overview charts,
 * alignment map, 3D corridor, drawing viewer, structures register, quality panel) go through LazyFeature so
 * their libraries load only when opened.
 *
 * Props: tab, run, ctx = {openFinding, decide, bulk, selectedId, goLibrary}.
 */
import EvidenceRegister from "./EvidenceRegister";
import ExtractedData from "./ExtractedData";
import LazyFeature from "./LazyFeature";
import SummaryTab from "./SummaryTab";
import SupportingTab from "./SupportingTab";
import VerificationTab from "./VerificationTab";
import { scopeOf } from "./shared";

/** @param {{tab:string, run:object, ctx:object}} props */
export default function TabPanels({ tab, run, ctx }) {
  const { openFinding, decide, bulk, selectedId, goLibrary } = ctx;
  const open = f => openFinding(typeof f === "string" ? run.findings.find(x => x.id === f) : f);
  switch (tab) {
    case "verification":
      return <VerificationTab findings={run.findings.filter(f => scopeOf(f) === "dpr")} selectedId={selectedId} onOpen={openFinding} onDecide={decide} onBulk={bulk} />;
    case "evidence": return <EvidenceRegister findings={run.findings} runId={run.id} onOpen={openFinding} />;
    case "extracted": return <ExtractedData run={run} />;
    case "supporting":
      return <SupportingTab run={run} selectedId={selectedId} onOpen={openFinding} onDecide={decide} onBulk={bulk} onGoLibrary={goLibrary} />;
    case "overview": return <LazyFeature group="charts" name="RunCharts" title="The overview charts" run={run} onOpenFinding={open} />;
    case "map": return <LazyFeature group="geo" name="AlignmentMap" title="The alignment map" run={run} onOpenFinding={open} />;
    case "corridor": return <LazyFeature group="geo" name="Corridor3D" title="The 3D corridor" run={run} onOpenFinding={open} />;
    case "drawings": return <LazyFeature group="drawings" name="DrawingViewer" title="The drawing viewer" run={run} onOpenFinding={open} />;
    case "structures": return <LazyFeature group="structures" name="StructuresRegister" title="The structures register" run={run} />;
    case "quality": return <LazyFeature group="quality" name="QualityPanel" title="The review-quality panel" run={run} />;
    case "summary": return <SummaryTab run={run} onOpenFinding={open} />;
    default: return null;
  }
}
