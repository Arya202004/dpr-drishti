/**
 * @module   features/review/Observations
 * @layer    ui
 * @stability stub
 *
 * STUB (owner: review-workspace agent). COPY_DECK B4 (list) and B5 (detail with the source pane, re-grade and dismiss
 * forms). Contract: `{ review, route, me, reload }`; `route.params.item` is the selected observation id
 * (/reviews/<rid>/observations/<oid>). Actions: POST /api/v2/reviews/<rid>/observations/<oid>/{decision,grade,
 * countersign,remarks,proposal}; then `reload()`.
 */
import { GradeTag, SourceRefs, StatusTag, Table } from "../../app/components";
import { navigate } from "../../app/router";

const RANK = { Critical: 0, Major: 1, Minor: 2, Advisory: 3 };

export default function Observations({ review, route }) {
  const rows = review.observations;
  return (
    <Table
      caption={`Observations - ${rows.length} (all documents, all grades)`}
      dense
      rows={rows}
      selectedKey={route.params.item}
      onRowClick={(o, opt) => navigate(`/reviews/${review.id}/observations/${o.id}`, opt)}
      defaultSort={{ id: "grade", dir: "asc" }}
      columns={[
        { id: "id", label: "No.", sort: o => o.id, width: 72 },
        { id: "grade", label: "Grade", sort: o => RANK[o.grade.display], render: o => <GradeTag grade={o.grade.display} /> },
        { id: "title", label: "Observation", render: o => o.title },
        { id: "status", label: "Decision", render: o => <StatusTag code={o.status.code}>{o.status.label}</StatusTag> },
        { id: "src", label: "Source", render: o => <span onClick={e => e.stopPropagation()}><SourceRefs refs={o.refs} short /></span> },
      ]}
    />
  );
}
