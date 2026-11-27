import { useMemo } from 'react';
import { Card, Kpi, Loading, Plot, SERIES, MUTED, useApi } from '../components/ui';
import { formatPercent, formatPounds, humanize, type Opportunity } from '../api';

interface Overview {
  kpis: Record<string, number | string>;
  monthlyRevenue: { month: string; revenue: number; activeCustomers: number; medianOrderValue: number; isPartial: boolean }[];
  headlineFindings: { title: string; value: string; detail: string }[];
  categoryShares: Record<string, number>;
}

export function OverviewPage() {
  const { data, error } = useApi<Overview>('/api/overview');
  const all = useApi<Opportunity[]>('/api/opportunities?limit=500');
  // Scores rank within a type, so the overview shows the leading opportunity of each type
  const top = useMemo(() => {
    const seen = new Set<string>();
    return (all.data?.data ?? []).filter((item) => (seen.has(item.type) ? false : (seen.add(item.type), true)));
  }, [all.data]);
  const monthly = data?.data.monthlyRevenue ?? [];
  const revenueTraces = useMemo(() => {
    const full = monthly.filter((row) => !row.isPartial);
    const partial = monthly.filter((row) => row.isPartial);
    return [
      { type: 'scatter', mode: 'lines+markers', name: 'Net revenue', x: full.map((row) => row.month), y: full.map((row) => row.revenue),
        line: { color: SERIES[0], width: 2 }, marker: { size: 6 }, hovertemplate: '%{x}<br>£%{y:,.0f}<extra></extra>' },
      { type: 'scatter', mode: 'markers', name: 'Dec 2011 (9 days)', x: partial.map((row) => row.month), y: partial.map((row) => row.revenue),
        marker: { size: 8, color: MUTED }, hovertemplate: '%{x} (partial month)<br>£%{y:,.0f}<extra></extra>' },
    ];
  }, [monthly]);
  const categoryTrace = useMemo(() => {
    const entries = Object.entries(data?.data.categoryShares ?? {}).sort((a, b) => a[1] - b[1]);
    return [{ type: 'bar', orientation: 'h', x: entries.map(([, value]) => value * 100), y: entries.map(([key]) => humanize(key)), marker: { color: SERIES[0] },
      hovertemplate: '%{y}: %{x:.1f}% of revenue<extra></extra>' }];
  }, [data]);
  if (!data) return <Loading error={error} />;
  const kpis = data.data.kpis;
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">Overview</div>
          <h1>From transactions to ranked business opportunities</h1>
          <p>A UK gift wholesaler's 2009–2011 transactions, cleaned and enriched with World Bank and UN Comtrade context, turned into scored customer, product, and market opportunities with the evidence behind each one.</p>
        </div>
      </div>
      <div className="grid grid-4">
        <Kpi label="Net merchandise revenue" value={formatPounds(Number(kpis.netRevenue))} detail={`${String(kpis.dateFrom).slice(0, 10)} to ${String(kpis.dateTo).slice(0, 10)}`} />
        <Kpi label="Identified customers" value={Number(kpis.customers).toLocaleString()} detail={`${formatPercent(Number(kpis.repeatCustomerShare))} ordered more than once`} />
        <Kpi label="Products" value={Number(kpis.products).toLocaleString()} detail={`Median order ${formatPounds(Number(kpis.medianOrderValue))}`} />
        <Kpi label="Countries" value={String(kpis.countries)} detail={`${formatPercent(Number(kpis.exportRevenueShare), 1)} of revenue from outside the UK`} />
      </div>
      <div className="grid grid-4" style={{ marginTop: 16 }}>
        {data.data.headlineFindings.map((finding) => (
          <section key={finding.title} className="card finding">
            <div className="eyebrow">{finding.title}</div>
            <div className="kpi-value">{finding.value}</div>
            <div className="kpi-detail">{finding.detail}</div>
          </section>
        ))}
      </div>
      <div className="grid grid-3" style={{ marginTop: 16 }}>
        <Card title="Monthly revenue" className="span-2" note="Revenue builds from September and peaks in November each year; December 2011 contains only nine days.">
          <Plot data={revenueTraces} layout={{ yaxis: { tickprefix: '£', tickformat: ',.2s' }, showlegend: true }} height={300} />
        </Card>
        <Card title="Revenue by category" note="Keyword taxonomy over product descriptions; 'other' holds unmatched items.">
          <Plot data={categoryTrace} layout={{ margin: { l: 110 }, xaxis: { ticksuffix: '%' } }} height={300} />
        </Card>
      </div>
      <Card title="Leading opportunity of each type" className="" action={<a href="#/opportunities">Open explorer →</a>}>
        {all.data ? (
          <div className="table-scroll">
            <table>
              <thead><tr><th className="num">Score</th><th>Opportunity</th><th>Type</th><th>Confidence</th><th>Evidence</th></tr></thead>
              <tbody>
                {top.map((item) => (
                  <tr key={item.id} className="clickable" onClick={() => { window.location.hash = `#/opportunities?id=${item.id}`; }}>
                    <td className="num">{item.score.value.toFixed(1)}</td>
                    <td>{item.title}<div className="muted" style={{ fontSize: 12 }}>{item.explanation.slice(0, 140)}…</div></td>
                    <td>{humanize(item.type)}</td>
                    <td><span className={`badge ${item.confidence.label}`}>{item.confidence.label.toLowerCase()}</span></td>
                    <td><span className={`badge ${item.evidenceType}`}>{item.evidenceType}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <Loading error={all.error} />}
      </Card>
    </>
  );
}
