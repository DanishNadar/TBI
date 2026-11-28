import { useMemo, useState } from 'react';
import { Card, FigureCard, Loading, Segmented, useApi, type FigureEntry } from '../components/ui';

interface Research {
  hypothesisTests: { id: string; question: string; test: string; unit: string; n: string; statistic: number; pValue: number; pHolm: number; pBH: number; effect: string; rejectAt05Holm: boolean }[];
  experiments: { definitions: Record<string, { name: string; hypothesis: string }>; experimentE: { rankingComparison: Record<string, number | string>[]; engineVsRfm: { k: number; difference: number; ciLow: number; ciHigh: number; pValue: number } } } | null;
  figures: Record<string, FigureEntry>;
}

const formatP = (value: number) => (value < 0.001 ? '< 0.001' : value.toFixed(3));

export function ResearchPage() {
  const { data, error } = useApi<Research>('/api/research');
  const groups = useMemo(() => Array.from(new Set(Object.values(data?.data.figures ?? {}).map((figure) => figure.group))), [data]);
  const [group, setGroup] = useState('Research');
  if (!data) return <Loading error={error} />;
  const research = data.data;
  const engine = research.experiments?.experimentE;
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">Research Findings</div>
          <h1>Can behaviour, product relationships, and context beat descriptive analytics?</h1>
          <p>Hypotheses, tests, and the evidence for each conclusion. All results are computed from the pipeline outputs; nothing on this page is hand-entered.</p>
        </div>
      </div>
      {research.experiments && (
        <Card title="Research hypotheses (Experiments A–E)">
          <table><thead><tr><th>Experiment</th><th>Hypothesis</th></tr></thead>
            <tbody>{Object.entries(research.experiments.definitions).map(([id, definition]) => (
              <tr key={id}><td><strong>{id}: {definition.name}</strong></td><td>{definition.hypothesis}</td></tr>
            ))}</tbody></table>
          {engine && (
            <p className="callout detail-section">
              <strong>Experiment E result:</strong> at the 2011-09-01 backtest, the engine's top {engine.engineVsRfm.k} customers held {(Number(engine.rankingComparison[0][`revenueCaptureAt${engine.engineVsRfm.k}`]) * 100).toFixed(1)}% of the next 90 days' revenue,
              versus {(Number(engine.rankingComparison[1][`revenueCaptureAt${engine.engineVsRfm.k}`]) * 100).toFixed(1)}% for the RFM ranking: a difference of {(engine.engineVsRfm.difference * 100).toFixed(1)} points
              (95% CI {(engine.engineVsRfm.ciLow * 100).toFixed(1)} to {(engine.engineVsRfm.ciHigh * 100).toFixed(1)}, bootstrap p {formatP(engine.engineVsRfm.pValue)}).
            </p>
          )}
        </Card>
      )}
      <Card title="Confirmatory hypothesis tests" className="" note="Holm controls the family-wise error rate; Benjamini–Hochberg controls the false discovery rate. With large samples, effect sizes matter more than p-values.">
        <div className="table-scroll"><table>
          <thead><tr><th>ID</th><th>Question</th><th>Test (unit)</th><th>n</th><th className="num">p</th><th className="num">p Holm</th><th className="num">p BH</th><th>Effect</th></tr></thead>
          <tbody>{research.hypothesisTests.map((test) => (
            <tr key={test.id}><td>{test.id}</td><td>{test.question}</td><td>{test.test} <span className="muted">({test.unit})</span></td><td>{test.n}</td>
              <td className="num">{formatP(test.pValue)}</td><td className="num">{formatP(test.pHolm)}</td><td className="num">{formatP(test.pBH)}</td><td>{test.effect}</td></tr>
          ))}</tbody>
        </table></div>
      </Card>
      <div className="controls" style={{ marginTop: 20 }}>
        <h2 style={{ marginRight: 8 }}>Figures and interpretations</h2>
        <Segmented options={groups.map((value) => ({ value, label: value }))} value={group} onChange={setGroup} />
      </div>
      <div className="grid grid-2">
        {Object.entries(research.figures).filter(([, figure]) => figure.group === group).map(([name, figure]) => <FigureCard key={name} name={name} figure={figure} />)}
      </div>
      <Card title="Limitations" className="detail-section">
        <ul className="plain">
          <li>One UK wholesaler, December 2009 – December 2011; customers are mostly businesses, so findings describe B2B gift wholesale, not consumers.</li>
          <li>Country is the only location field; there are no customer coordinates, so geographic analysis is country-level.</li>
          <li>Predictions are retrospective backtests. Predicted sales are not causal or incremental; uplift and margin figures are explicit assumptions.</li>
          <li>Product categories come from keyword rules; HS-chapter links to UN Comtrade are approximate and graded by confidence.</li>
          <li>A low repeat-purchase probability means no order is expected within 60 days, not permanent churn.</li>
        </ul>
      </Card>
    </>
  );
}
