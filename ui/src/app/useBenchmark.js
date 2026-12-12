/**
 * @module   app/useBenchmark
 * @layer    ui
 * @stability stable
 *
 * Live sample-benchmark figures. Finds a saved sample analysis in the history list and reads its Review-quality
 * payload, so every number shown on Home, About and the Quality panel comes from the server's current scoring
 * (server/demo/ground_truth.json) and never from a constant.
 *
 * Returns `{ B, loading }`; `B` is the benchmark block (`found/total` core, `extended_found/extended_total`, `rows`,
 * `known_misses`) or null when no sample analysis is stored yet.
 */
import { useApi } from "./api";

export function useBenchmark() {
  const hist = useApi("/api/history?kind=dpr");
  const items = hist.data?.items || [];
  const sample = items.find(i => i.showcase) || items.find(i => /demo|sample/i.test(i.title || "")) || null;
  const q = useApi(sample ? `/api/runs/${sample.id}/quality` : null);
  return { B: q.data?.benchmark || null, loading: hist.loading || q.loading };
}
