import { useEffect, useMemo, useState } from 'react';
import { Badge, Card, Loading, Plot, SERIES, useApi } from '../components/ui';
import { formatPounds, humanize, type Opportunity } from '../api';

const TYPES = ['customer_growth', 'customer_retention', 'cross_sell', 'segment_product_demand', 'product_bundle', 'market_growth', 'market_category', 'market_investigate'];

function selectedFromHash(): string | null {
  const query = window.location.hash.split('?')[1];
  return query ? new URLSearchParams(query).get('id') : null;
}

function valueText(value: number | string | null, unit: string | null): string {
  if (value === null || value === undefined) return '—';
  if (typeof value === 'string') return value;
  if (unit === 'GBP') return formatPounds(value);
  if (unit === 'probability' || unit === 'share' || unit === 'confidence') return `${(value * 100).toFixed(1)}%`;
  return `${value.toLocaleString('en-GB', { maximumFractionDigits: 2 })}${unit ? ` ${unit}` : ''}`;
}

export function OpportunityDetail({ item }: { item: Opportunity }) {
  const decomposition = useMemo(() => item.score.components.map((component, index) => ({
    type: 'bar', orientation: 'h', name: humanize(component.name), x: [component.contribution], y: ['score'],
    marker: { color: SERIES[index % SERIES.length], line: { color: '#ffffff', width: 2 } },
    hovertemplate: `${humanize(component.name)}<br>normalized ${component.value.toFixed(2)} × weight ${component.weight}<br>= %{x:.1f} points` +
      (component.rawValue !== null ? `<br>raw: ${component.rawValue.toLocaleString('en-GB', { maximumFractionDigits: 3 })} ${component.rawUnit ?? ''}` : '') + '<extra></extra>',
  })), [item]);
  const outcome = item.predictedOutcome;
  return (
    <Card>
      <div className="eyebrow">{humanize(item.type)} · rank {item.rank}</div>
      <h2 style={{ marginTop: 4 }}>{item.title}</h2>
      <div style={{ display: 'flex', gap: 6, marginTop: 8, flexWrap: 'wrap' }}>
        <Badge kind={item.confidence.label}>{item.confidence.label.toLowerCase()} confidence ({item.confidence.score.toFixed(0)})</Badge>
        <Badge kind={item.evidenceType} />
        {item.target.customerRef && <Badge kind="neutral">{item.target.customerRef}</Badge>}
        {item.target.countryName && <Badge kind="neutral">{item.target.countryName}</Badge>}
      </div>
      <div className="detail-section">
        <h3>Score {item.score.value.toFixed(1)} / 100</h3>
        <Plot data={decomposition} layout={{ barmode: 'stack', xaxis: { range: [0, 100], ticksuffix: ' pts' }, yaxis: { visible: false }, margin: { l: 10, t: 4, b: 30 }, showlegend: true, legend: { orientation: 'h', y: -0.7, x: 0 } }} height={140} />
        <p className="muted" style={{ fontSize: 12 }}>{item.score.definition}. {item.score.scale}.</p>
      </div>
      {outcome && (
        <div className="detail-section callout">
          <strong>Predicted outcome:</strong> {outcome.metric} = {valueText(outcome.value, outcome.unit)}
          {outcome.intervalLow !== null && outcome.intervalHigh !== null && <> (80% range {valueText(outcome.intervalLow, outcome.unit)} – {valueText(outcome.intervalHigh, outcome.unit)})</>}
        </div>
      )}
      <div className="detail-section"><h3>Why</h3><p>{item.explanation}</p></div>
      <div className="detail-section">
        <h3>Supporting evidence</h3>
        <div className="evidence">
          {item.evidence.map((evidence) => (
            <div key={evidence.label} style={{ display: 'contents' }}>
              <div>{evidence.label}<div className="src">{evidence.source} · {evidence.evidenceType}</div></div>
              <div className="num" style={{ textAlign: 'right', fontVariantNumeric: 'tabular-nums' }}>{valueText(evidence.value, evidence.unit)}</div>
            </div>
          ))}
        </div>
      </div>
      <div className="detail-section"><h3>Suggested action</h3><p>{item.suggestedAction}</p></div>
      {item.estimatedValue && (
        <div className="detail-section">
          <h3>{item.estimatedValue.description}: {formatPounds(item.estimatedValue.value)}</h3>
          <ul className="plain">{item.estimatedValue.assumptions.map((text) => <li key={text}>{text}</li>)}</ul>
        </div>
      )}
      <div className="detail-section"><h3>Uncertainty</h3><p>{item.uncertainty}</p></div>
      <div className="detail-section"><h3>Limitations</h3><ul className="plain">{item.limitations.map((text) => <li key={text}>{text}</li>)}</ul></div>
      <p className="muted mono" style={{ marginTop: 14 }}>{item.id} · models: {item.models.join(', ')} · engine v{item.modelVersion} · data {item.analysisPeriod.dataFrom} – {item.analysisPeriod.dataTo}</p>
    </Card>
  );
}

export function OpportunitiesPage() {
  const [category, setCategory] = useState('');
  const [type, setType] = useState('');
  const [confidence, setConfidence] = useState('');
  const [evidenceType, setEvidenceType] = useState('');
  const [query, setQuery] = useState('');
  const [minScore, setMinScore] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(selectedFromHash());
  const params = new URLSearchParams({ limit: '500', minScore: String(minScore) });
  if (category) params.set('category', category);
  if (type) params.set('type', type);
  if (confidence) params.set('confidence', confidence);
  if (evidenceType) params.set('evidenceType', evidenceType);
  if (query.trim().length > 1) params.set('q', query.trim());
  const { data, error } = useApi<Opportunity[]>(`/api/opportunities?${params}`);
  const items = data?.data ?? [];
  useEffect(() => {
    if (items.length && !items.some((item) => item.id === selectedId)) setSelectedId(items[0].id);
  }, [items, selectedId]);
  const selected = items.find((item) => item.id === selectedId) ?? null;
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">Opportunity Explorer</div>
          <h1>Ranked opportunities with their evidence</h1>
          <p>Every opportunity carries a decomposed 0–100 priority score, a predicted outcome where a model supports one, the observed evidence, confidence, and limitations. Scores rank within a type; they are not probabilities.</p>
        </div>
      </div>
      <div className="controls">
        <select value={category} onChange={(event) => { setCategory(event.target.value); setType(''); }} aria-label="Category">
          <option value="">All categories</option><option value="customer">Customers</option><option value="product">Products</option><option value="market">Markets</option>
        </select>
        <select value={type} onChange={(event) => setType(event.target.value)} aria-label="Type">
          <option value="">All types</option>
          {TYPES.map((value) => <option key={value} value={value}>{humanize(value)}</option>)}
        </select>
        <select value={confidence} onChange={(event) => setConfidence(event.target.value)} aria-label="Confidence">
          <option value="">Any confidence</option>{['HIGH', 'MEDIUM', 'LOW', 'EMERGING'].map((value) => <option key={value} value={value}>{value.toLowerCase()}</option>)}
        </select>
        <select value={evidenceType} onChange={(event) => setEvidenceType(event.target.value)} aria-label="Evidence type">
          <option value="">Any evidence</option><option value="demonstrated">demonstrated</option><option value="predicted">predicted</option><option value="speculative">speculative</option>
        </select>
        <label className="muted">Min score <input type="number" min={0} max={100} step={5} value={minScore} onChange={(event) => setMinScore(Number(event.target.value))} style={{ width: 64 }} /></label>
        <input type="search" placeholder="Search country, product…" value={query} onChange={(event) => setQuery(event.target.value)} />
        <span className="muted">{data?.pagination?.total ?? 0} opportunities</span>
      </div>
      {!data ? <Loading error={error} /> : (
        <div className="grid grid-2" style={{ alignItems: 'start' }}>
          <div className="opp-list">
            {items.slice(0, 200).map((item) => (
              <button key={item.id} type="button" className={`opp-row ${item.id === selectedId ? 'selected' : ''}`} onClick={() => setSelectedId(item.id)}>
                <div className="score-pill">{item.score.value.toFixed(0)}<small>score</small></div>
                <div>
                  <div className="opp-title">{item.title}</div>
                  <div className="opp-sub">{humanize(item.type)}{item.target.countryName ? ` · ${item.target.countryName}` : ''}{item.predictedOutcome ? ` · ${item.predictedOutcome.unit === 'GBP' ? formatPounds(item.predictedOutcome.value) : `${(item.predictedOutcome.value * 100).toFixed(0)}%`} predicted` : ''}</div>
                </div>
                <Badge kind={item.confidence.label} />
              </button>
            ))}
            {items.length > 200 && <p className="muted">Showing the first 200; narrow the filters to see more.</p>}
            {items.length === 0 && <div className="empty">No opportunities match these filters.</div>}
          </div>
          <div style={{ position: 'sticky', top: 16 }}>{selected ? <OpportunityDetail item={selected} /> : null}</div>
        </div>
      )}
    </>
  );
}
