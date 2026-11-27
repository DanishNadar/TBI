import { useMemo, useState } from 'react';
import { Card, FigureGallery, Loading, Plot, SERIES, MUTED, useApi } from '../components/ui';
import { formatPercent, formatPounds } from '../api';

interface SegmentProfile { cluster: number; name: string; customers: number; customerShare: number; revenueShare: number; medianSpend: number; medianOrders: number;
  medianRecencyDays: number; medianOrderValue: number; topCategories: string; topCountries: string; interpretation: string; strategy: string }
interface Segments { kmeans: SegmentProfile[]; rfm: { rfmSegment: string; customers: number; revenue: number; medianRecency: number; medianFrequency: number }[];
  rfmRules: { segment: string; rule: string; meaning: string }[]; cohortRetention: Record<string, string | number>[] }
interface CustomerRow { customerRef: string; countryName: string; segment: string; rfmSegment: string; spendLast12mBand: string; purchaseProbability60d: number; predictedSpend90d: number; priorityScore: number; daysSinceLastOrder: number }
interface Insight extends CustomerRow { explanation: string; predictedSpend90dInterval80: [number, number]; ordersBand: string; spendToDateBand: string;
  recommendations: { rank: number; productId: string; description: string; becauseBought: string | null; ruleConfidence: number | null }[]; opportunityIds: string[] }

function CustomerInsight({ reference }: { reference: string }) {
  const { data, error } = useApi<Insight>(`/api/customers/${reference}/insights`);
  if (!data) return <Loading error={error} />;
  const insight = data.data;
  return (
    <Card title={insight.customerRef} note="Pseudonymous reference; spend shown in bands to avoid exposing exact account values.">
      <div className="grid grid-2">
        <div><div className="eyebrow">P(order within 60 days)</div><div className="kpi-value" style={{ fontSize: 20 }}>{formatPercent(insight.purchaseProbability60d)}</div></div>
        <div><div className="eyebrow">Predicted spend, 90 days</div><div className="kpi-value" style={{ fontSize: 20 }}>{formatPounds(insight.predictedSpend90d)}</div>
          <div className="kpi-detail">80% of similar customers: {formatPounds(insight.predictedSpend90dInterval80[0])}–{formatPounds(insight.predictedSpend90dInterval80[1])}</div></div>
      </div>
      <p className="detail-section">{insight.countryName} · {insight.segment} · RFM: {insight.rfmSegment} · {insight.ordersBand} orders · spend to date {insight.spendToDateBand} · last order {insight.daysSinceLastOrder} days ago</p>
      <div className="detail-section callout"><strong>Model reasons:</strong> {insight.explanation}</div>
      <div className="detail-section">
        <h3>Recommended new products</h3>
        <table><tbody>
          {insight.recommendations.map((item) => (
            <tr key={item.productId}><td>{item.rank}. {item.description}</td><td className="muted">{item.becauseBought ? `with ${item.becauseBought.toLowerCase()} (${formatPercent(item.ruleConfidence)})` : 'similar customers'}</td></tr>
          ))}
        </tbody></table>
      </div>
    </Card>
  );
}

export function CustomersPage() {
  const segments = useApi<Segments>('/api/segments');
  const customers = useApi<CustomerRow[]>('/api/customers?limit=60');
  const [selected, setSelected] = useState<string | null>(null);
  const segmentChart = useMemo(() => {
    const rows = segments.data?.data.kmeans ?? [];
    const names = rows.map((row) => row.name.split(' (')[0]);
    return [
      { type: 'bar', orientation: 'h', name: 'Share of customers', y: names, x: rows.map((row) => row.customerShare * 100), marker: { color: MUTED }, hovertemplate: '%{y}<br>%{x:.1f}% of customers<extra></extra>' },
      { type: 'bar', orientation: 'h', name: 'Share of revenue', y: names, x: rows.map((row) => row.revenueShare * 100), marker: { color: SERIES[0] }, hovertemplate: '%{y}<br>%{x:.1f}% of revenue<extra></extra>' },
    ];
  }, [segments.data]);
  const rfmChart = useMemo(() => {
    const rows = [...(segments.data?.data.rfm ?? [])].sort((a, b) => a.revenue - b.revenue);
    return [{ type: 'bar', orientation: 'h', y: rows.map((row) => row.rfmSegment), x: rows.map((row) => row.revenue), marker: { color: SERIES[0] },
      customdata: rows.map((row) => row.customers), hovertemplate: '%{y}<br>£%{x:,.0f} from %{customdata} customers<extra></extra>' }];
  }, [segments.data]);
  if (!segments.data) return <Loading error={segments.error} />;
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">Customer Intelligence</div>
          <h1>Segments, retention, and who to call next</h1>
          <p>RFM rules are the traditional baseline. Behavioural K-Means segments were named from their measured profiles after clustering. Predictions are probabilities of ordering soon, never verdicts that a customer has churned.</p>
        </div>
      </div>
      <div className="grid grid-2">
        <Card title="Behavioural segments (K-Means)" note="Customers form a continuum along engagement; segments are stable (bootstrap ARI ≥ 0.8) but not sharply separated.">
          <Plot data={segmentChart} layout={{ barmode: 'group', margin: { l: 240 }, xaxis: { ticksuffix: '%' } }} height={260} />
        </Card>
        <Card title="RFM baseline segments by revenue">
          <Plot data={rfmChart} layout={{ margin: { l: 150 }, xaxis: { tickprefix: '£', tickformat: ',.2s' } }} height={260} />
        </Card>
      </div>
      <Card title="Segment profiles and strategies" className="">
        <div className="table-scroll"><table>
          <thead><tr><th>Segment</th><th className="num">Customers</th><th className="num">Revenue share</th><th className="num">Median spend</th><th className="num">Median orders</th><th className="num">Days since order</th><th>Top categories</th><th>Strategy</th></tr></thead>
          <tbody>{segments.data.data.kmeans.map((row) => (
            <tr key={row.cluster}><td><strong>{row.name}</strong><div className="muted" style={{ fontSize: 12 }}>{row.interpretation}</div></td><td className="num">{row.customers.toLocaleString()}</td>
              <td className="num">{formatPercent(row.revenueShare, 1)}</td><td className="num">{formatPounds(row.medianSpend)}</td><td className="num">{row.medianOrders}</td>
              <td className="num">{Math.round(row.medianRecencyDays)}</td><td className="muted">{row.topCategories}</td><td>{row.strategy}</td></tr>
          ))}</tbody>
        </table></div>
      </Card>
      <div className="grid grid-2" style={{ marginTop: 16, alignItems: 'start' }}>
        <Card title="Highest-priority customers" note="Click a row for the customer's insight document (the same JSON Terrata would request).">
          {customers.data ? (
            <div className="table-scroll"><table>
              <thead><tr><th>Customer</th><th>Country</th><th className="num">P(order 60d)</th><th className="num">Pred. 90-day spend</th><th className="num">Score</th></tr></thead>
              <tbody>{customers.data.data.map((row) => (
                <tr key={row.customerRef} className={`clickable ${row.customerRef === selected ? 'selected' : ''}`} onClick={() => setSelected(row.customerRef)}>
                  <td className="mono">{row.customerRef}</td><td>{row.countryName}</td><td className="num">{formatPercent(row.purchaseProbability60d)}</td>
                  <td className="num">{formatPounds(row.predictedSpend90d)}</td><td className="num">{row.priorityScore.toFixed(1)}</td>
                </tr>
              ))}</tbody>
            </table></div>
          ) : <Loading error={customers.error} />}
        </Card>
        <div>{selected ? <CustomerInsight reference={selected} /> : <div className="card empty">Select a customer to see predictions, reasons, and recommended products.</div>}</div>
      </div>
      <h2 style={{ margin: '24px 0 12px' }}>Analysis</h2>
      <FigureGallery names={['cust_cohort_retention', 'surv_kaplan_meier', 'surv_cox_hazard_ratios', 'value_model_comparison', 'value_decile_calibration', 'seg_pca_projection', 'seg_profiles', 'seg_model_selection', 'cust_rfm_distributions', 'cust_purchase_intervals']} />
    </>
  );
}
