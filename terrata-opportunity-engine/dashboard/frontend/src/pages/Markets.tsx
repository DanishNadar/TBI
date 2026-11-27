import { useMemo, useState } from 'react';
import { Card, FigureGallery, Loading, Plot, SERIES, Segmented, useApi } from '../components/ui';
import { MarketMap, type MapMetric } from '../components/MarketMap';
import { formatPercent, formatPounds, humanize, type Market, type MarketDetail } from '../api';

const METRICS: { value: MapMetric; label: string }[] = [
  { value: 'revenue', label: 'Revenue' }, { value: 'marketScore', label: 'Priority score' }, { value: 'forecastNextQuarter', label: 'Forecast' },
  { value: 'repeatRate', label: 'Repeat rate' }, { value: 'customers', label: 'Customers' },
];

function CountryProfile({ code }: { code: string }) {
  const { data, error } = useApi<MarketDetail>(`/api/markets/${code}`);
  const trend = useMemo(() => data ? [{ type: 'bar', x: data.data.monthlyRevenue.map((row) => row.month), y: data.data.monthlyRevenue.map((row) => row.revenue),
    marker: { color: SERIES[0] }, hovertemplate: '%{x}<br>£%{y:,.0f}<extra></extra>' }] : [], [data]);
  const preference = useMemo(() => {
    if (!data) return [];
    const entries = Object.entries(data.data.categoryPreferenceIndex).sort((a, b) => a[1] - b[1]);
    return [{ type: 'bar', orientation: 'h', x: entries.map(([, value]) => value), y: entries.map(([key]) => humanize(key)),
      marker: { color: entries.map(([, value]) => (value >= 100 ? SERIES[1] : SERIES[0])) }, hovertemplate: '%{y}: index %{x:.0f}<extra></extra>' }];
  }, [data]);
  if (!data) return <Loading error={error} />;
  const market = data.data;
  return (
    <Card title={market.countryName} action={<span className={`badge ${market.dataQuality === 'adequate' ? 'HIGH' : market.dataQuality === 'thin' ? 'LOW' : 'EMERGING'}`}>data {market.dataQuality}</span>}>
      <div className="grid grid-3">
        <div><div className="eyebrow">Revenue</div><div className="kpi-value" style={{ fontSize: 20 }}>{formatPounds(market.revenue)}</div><div className="kpi-detail">{formatPercent(market.revenueShare, 2)} of total</div></div>
        <div><div className="eyebrow">Customers</div><div className="kpi-value" style={{ fontSize: 20 }}>{market.customers}</div><div className="kpi-detail">repeat {formatPercent(market.repeatRate)} ({formatPercent(market.repeatRateInterval[0])}–{formatPercent(market.repeatRateInterval[1])})</div></div>
        <div><div className="eyebrow">Forecast Dec–Feb</div><div className="kpi-value" style={{ fontSize: 20 }}>{formatPounds(market.forecastNextQuarter)}</div>
          <div className="kpi-detail">{market.forecastInterval ? `80%: ${formatPounds(market.forecastInterval[0])}–${formatPounds(market.forecastInterval[1])}` : 'not modelled (home market or too few customers)'}</div></div>
      </div>
      <div className="detail-section"><h3>Monthly revenue</h3><Plot data={trend} layout={{ yaxis: { tickprefix: '£', tickformat: ',.2s' }, margin: { t: 4 } }} height={180} /></div>
      {preference.length > 0 && <div className="detail-section"><h3>Category preference (100 = average share)</h3><Plot data={preference} layout={{ margin: { l: 110, t: 4 } }} height={220} /></div>}
      <div className="detail-section">
        <h3>Market context (World Bank, UN Comtrade; 2010 values)</h3>
        <table><tbody>
          <tr><td>GDP per capita</td><td className="num">{market.context.gdpPerCapitaUsd2010 ? `US$${market.context.gdpPerCapitaUsd2010.toLocaleString()}` : '—'}</td></tr>
          <tr><td>Household consumption per capita</td><td className="num">{market.context.householdConsumptionPerCapitaUsd2010 ? `US$${market.context.householdConsumptionPerCapitaUsd2010.toLocaleString()}` : '—'}</td></tr>
          <tr><td>Internet users</td><td className="num">{market.context.internetUsersPct2010 ?? '—'}%</td></tr>
          <tr><td>Imports from UK, mapped HS chapters</td><td className="num">{market.context.ukImportsMappedChaptersUsd2010 ? `US$${(market.context.ukImportsMappedChaptersUsd2010 / 1e6).toFixed(1)}M` : '—'}</td></tr>
          <tr><td>Distance from UK</td><td className="num">{market.context.distanceFromUkKm?.toLocaleString() ?? '—'} km</td></tr>
        </tbody></table>
        <p className="card-note">Context describes the national market, not individual buyers. In the ablation it did not reliably improve forecasts, so it carries only 10% of the market score.</p>
      </div>
      {market.opportunityIds.length > 0 && <p className="card-note"><a href={`#/opportunities`}>{market.opportunityIds.length} opportunities</a> reference this market.</p>}
    </Card>
  );
}

export function MarketsPage() {
  const { data, error } = useApi<Market[]>('/api/markets');
  const [metric, setMetric] = useState<MapMetric>('revenue');
  const [selected, setSelected] = useState<string | null>('DEU');
  const ranked = useMemo(() => (data?.data ?? []).filter((market) => market.marketScore !== null).sort((a, b) => (b.marketScore ?? 0) - (a.marketScore ?? 0)), [data]);
  if (!data) return <Loading error={error} />;
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">Global Market Intelligence</div>
          <h1>Where demand is, and where it could grow</h1>
          <p>Country-level view only: the data record each customer's country, not their location. Click a country for its profile; market scores rank export markets with at least three customers.</p>
        </div>
        <Segmented options={METRICS} value={metric} onChange={setMetric} />
      </div>
      <div className="grid grid-3" style={{ alignItems: 'start' }}>
        <div className="span-2">
          <MarketMap markets={data.data} metric={metric} selected={selected} onSelect={setSelected} />
          <Card title="Export market ranking" className="" note="Score = 35% forecast revenue, 20% forecast growth vs last year, 20% shrunken repeat rate, 15% customer base, 10% purchasing-power context (percentiles).">
            <div className="table-scroll">
              <table>
                <thead><tr><th>#</th><th>Country</th><th className="num">Score</th><th className="num">Customers</th><th className="num">Repeat</th><th className="num">Forecast Dec–Feb</th><th>Cluster</th></tr></thead>
                <tbody>
                  {ranked.map((market, index) => (
                    <tr key={market.countryCode} className={`clickable ${market.countryCode === selected ? 'selected' : ''}`} onClick={() => setSelected(market.countryCode)}>
                      <td>{index + 1}</td><td>{market.countryName}</td><td className="num">{market.marketScore?.toFixed(1)}</td><td className="num">{market.customers}</td>
                      <td className="num">{formatPercent(market.repeatRate)}</td><td className="num">{formatPounds(market.forecastNextQuarter)}</td><td className="muted">{market.marketCluster}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
        <div>{selected ? <CountryProfile code={selected} /> : <div className="empty">Select a country</div>}</div>
      </div>
      <h2 style={{ margin: '24px 0 12px' }}>Analysis</h2>
      <FigureGallery names={['geo_external_ablation', 'geo_forecast_next_quarter', 'geo_gravity_regression', 'geo_market_clusters', 'geo_demand_trends', 'geo_category_index', 'geo_gdp_vs_order_value', 'geo_country_comparison']} />
    </>
  );
}
