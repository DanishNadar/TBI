import { useMemo, useState } from 'react';
import { Card, FigureGallery, Loading, Plot, SERIES, MUTED, useApi } from '../components/ui';
import { formatPercent, formatPounds, humanize, type Opportunity } from '../api';

interface Product { productId: string; description: string; category: string; revenue: number; units: number; invoices: number; customers: number; medianPrice: number;
  frequentlyBoughtWith: { productId: string; description: string; confidence: number; lift: number; baskets: number }[]; opportunityIds: string[] }
interface Performance { recommendations: { k: number; models: Record<string, number | string>[]; candidateRecall: number; coldStart: Record<string, number> } }

const LABELS: Record<string, string> = { popularity: 'Popularity', associationRules: 'Association rules', itemCF: 'Item-item CF', matrixFactorization: 'Matrix factorization',
  rankFusion: 'Rank fusion', reranker: 'Learned reranker' };

export function ProductsPage() {
  const [category, setCategory] = useState('');
  const products = useApi<Product[]>(`/api/products?limit=100${category ? `&category=${category}` : ''}`);
  const performance = useApi<Performance>('/api/models/performance');
  const bundles = useApi<Opportunity[]>('/api/opportunities?type=product_bundle&limit=10');
  const segmentDemand = useApi<Opportunity[]>('/api/opportunities?type=segment_product_demand&limit=10');
  const [selected, setSelected] = useState<string | null>(null);
  const product = products.data?.data.find((item) => item.productId === selected) ?? products.data?.data[0];
  const accuracy = useMemo(() => {
    const rows = performance.data?.data.recommendations.models ?? [];
    const metric = (name: string) => rows.map((row) => Number(row[name]));
    const labels = rows.map((row) => LABELS[String(row.method)]);
    return ['hitRateAt10', 'ndcgAt10', 'recallAt10'].map((name, index) => ({
      type: 'bar', name: { hitRateAt10: 'Hit rate@10', ndcgAt10: 'NDCG@10', recallAt10: 'Recall@10' }[name], x: labels, y: metric(name),
      error_y: { type: 'data', symmetric: false, array: rows.map((row) => Number(row[`${name}CiHigh`]) - Number(row[name])), arrayminus: rows.map((row) => Number(row[name]) - Number(row[`${name}CiLow`])), color: '#52514e', thickness: 1 },
      marker: { color: [SERIES[0], SERIES[1], MUTED][index] }, hovertemplate: '%{x}: %{y:.3f}<extra></extra>',
    }));
  }, [performance.data]);
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">Product Intelligence</div>
          <h1>What sells together, and what to recommend</h1>
          <p>Recommendations target products that are new to each customer and are evaluated on purchases made after the recommendation date (Sep–Dec 2011), never on the baskets used to build them.</p>
        </div>
      </div>
      <Card title="Recommendation accuracy on future purchases" note={performance.data ? `Candidate generation recalls ${formatPercent(performance.data.data.recommendations.candidateRecall)} of future new items; new customers receive the popularity fallback (hit rate@10 ${formatPercent(performance.data.data.recommendations.coldStart.hitRateAt10)}).` : undefined}>
        {performance.data ? <Plot data={accuracy} layout={{ barmode: 'group', yaxis: { tickformat: '.0%' } }} height={300} /> : <Loading error={performance.error} />}
      </Card>
      <div className="grid grid-2" style={{ marginTop: 16, alignItems: 'start' }}>
        <Card title="Top products" action={
          <select value={category} onChange={(event) => setCategory(event.target.value)} aria-label="Category filter">
            <option value="">All categories</option>
            {['home_decor', 'kitchen_dining', 'bags', 'lighting_candles', 'stationery_party', 'seasonal', 'textiles', 'toys_games', 'jewellery', 'garden_outdoor', 'other'].map((value) => <option key={value} value={value}>{humanize(value)}</option>)}
          </select>}>
          {products.data ? (
            <div className="table-scroll" style={{ maxHeight: 520, overflowY: 'auto' }}><table>
              <thead><tr><th>Product</th><th>Category</th><th className="num">Revenue</th><th className="num">Customers</th></tr></thead>
              <tbody>{products.data.data.map((item) => (
                <tr key={item.productId} className={`clickable ${item.productId === product?.productId ? 'selected' : ''}`} onClick={() => setSelected(item.productId)}>
                  <td>{item.description}<div className="muted mono">{item.productId}</div></td><td className="muted">{humanize(item.category)}</td>
                  <td className="num">{formatPounds(item.revenue)}</td><td className="num">{item.customers.toLocaleString()}</td>
                </tr>
              ))}</tbody>
            </table></div>
          ) : <Loading error={products.error} />}
        </Card>
        {product && (
          <Card title={product.description} note="Rules from invoice baskets before Sep 2011 with at least 30 co-occurrences.">
            <p className="muted">{humanize(product.category)} · median price £{product.medianPrice.toFixed(2)} · {product.invoices.toLocaleString()} invoices · {product.units.toLocaleString()} units</p>
            <div className="detail-section">
              <h3>Frequently bought with</h3>
              {product.frequentlyBoughtWith.length ? (
                <table><thead><tr><th>Product</th><th className="num">Confidence</th><th className="num">Lift</th><th className="num">Baskets</th></tr></thead>
                  <tbody>{product.frequentlyBoughtWith.map((rule) => (
                    <tr key={rule.productId}><td>{rule.description}</td><td className="num">{formatPercent(rule.confidence)}</td><td className="num">{rule.lift.toFixed(1)}×</td><td className="num">{rule.baskets}</td></tr>
                  ))}</tbody></table>
              ) : <p className="muted">No rule for this product reaches the top-500 list.</p>}
            </div>
          </Card>
        )}
      </div>
      <div className="grid grid-2" style={{ marginTop: 16 }}>
        <Card title="Bundle opportunities">
          {bundles.data ? <ul className="plain">{bundles.data.data.map((item) => <li key={item.id} style={{ marginBottom: 6 }}><strong>{item.title}</strong><br /><span className="muted">{item.explanation}</span></li>)}</ul> : <Loading error={bundles.error} />}
        </Card>
        <Card title="Rising products by segment">
          {segmentDemand.data ? <ul className="plain">{segmentDemand.data.data.map((item) => <li key={item.id} style={{ marginBottom: 6 }}><strong>{item.title}</strong><br /><span className="muted">{item.explanation}</span></li>)}</ul> : <Loading error={segmentDemand.error} />}
        </Card>
      </div>
      <h2 style={{ margin: '24px 0 12px' }}>Analysis</h2>
      <FigureGallery names={['rec_model_comparison', 'rec_top_rules', 'prod_copurchase_heatmap', 'rec_reranker_importance', 'prod_top_products', 'prod_category_seasonality', 'prod_basket_composition', 'rev_returns_by_category']} />
    </>
  );
}
