import { useMemo, useState } from 'react';
import { Card, FigureGallery, Loading, Plot, SERIES, MUTED, Segmented, useApi } from '../components/ui';
import { formatPounds } from '../api';

type Row = Record<string, number | string | null>;
interface Performance {
  repeatPurchase: { bestModel: string; horizonDays: number; splitSizes: Record<string, number>; positiveRates: Record<string, number>; models: Row[] };
  customerValue: { bestModel: string; models: Row[] };
  geographic: { ablation: Row[]; testPeriods: number[] };
  experiments: { customerAblation: Row[] } | null;
  featureImportance: Row[];
}

const num = (value: number | string | null, digits = 3) => (value === null || value === undefined || Number.isNaN(Number(value)) ? '—' : Number(value).toFixed(digits));

export function ModelLabPage() {
  const { data, error } = useApi<Performance>('/api/models/performance');
  const [task, setTask] = useState<'repeat' | 'value' | 'geo' | 'experiments'>('repeat');
  const repeatChart = useMemo(() => {
    const rows = [...(data?.data.repeatPurchase.models ?? [])].sort((a, b) => Number(a.prAuc) - Number(b.prAuc));
    return ['rocAuc', 'prAuc'].map((metric, index) => ({
      type: 'bar', orientation: 'h', name: metric === 'rocAuc' ? 'ROC-AUC' : 'PR-AUC', y: rows.map((row) => String(row.label)), x: rows.map((row) => Number(row[metric])),
      error_x: { type: 'data', symmetric: false, array: rows.map((row) => Number(row[`${metric}CiHigh`]) - Number(row[metric])), arrayminus: rows.map((row) => Number(row[metric]) - Number(row[`${metric}CiLow`])), color: '#52514e', thickness: 1 },
      marker: { color: SERIES[index] }, hovertemplate: '%{y}: %{x:.3f}<extra></extra>',
    }));
  }, [data]);
  const importanceChart = useMemo(() => {
    const rows = [...(data?.data.featureImportance ?? [])].slice(0, 15).reverse();
    return [{ type: 'bar', orientation: 'h', y: rows.map((row) => String(row.feature)), x: rows.map((row) => Number(row.importance)), marker: { color: SERIES[0] },
      error_x: { type: 'data', array: rows.map((row) => Number(row.std)), color: MUTED, thickness: 1 }, hovertemplate: '%{y}: %{x:.4f}<extra></extra>' }];
  }, [data]);
  const geoChart = useMemo(() => {
    const rows = data?.data.geographic.ablation ?? [];
    const families = ['ols', 'ridge', 'lasso', 'randomForest', 'gam'];
    const sets = [['transactionOnly', 'Transactions only'], ['transactionWorldBank', '+ World Bank'], ['transactionComtrade', '+ UN Comtrade'], ['combined', 'Combined']];
    const traces = sets.map(([key, label], index) => {
      const subset = families.map((family) => rows.find((row) => row.key === `${key}|${family}`));
      return { type: 'bar', name: label, x: families.map((family) => ({ ols: 'Multiple regression', ridge: 'Ridge', lasso: 'Lasso', randomForest: 'Random forest', gam: 'GAM' }[family])),
        y: subset.map((row) => Number(row?.maeLog)), marker: { color: SERIES[index] },
        error_y: { type: 'data', symmetric: false, array: subset.map((row) => Number(row?.maeLogCiHigh) - Number(row?.maeLog)), arrayminus: subset.map((row) => Number(row?.maeLog) - Number(row?.maeLogCiLow)), color: '#52514e', thickness: 1 },
        hovertemplate: `${label} · %{x}: %{y:.3f}<extra></extra>` };
    });
    const baseline = rows.find((row) => row.key === 'historicalBaseline');
    return { traces, baseline: baseline ? Number(baseline.maeLog) : null };
  }, [data]);
  if (!data) return <Loading error={error} />;
  const performance = data.data;
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">Model Lab</div>
          <h1>Every model, evaluated on the same held-out periods</h1>
          <p>Chronological splits throughout: hyperparameters chosen on a validation window, final models refit on train + validation, scored once on the test window. Intervals are customer- or country-clustered bootstrap 95% CIs.</p>
        </div>
        <Segmented options={[{ value: 'repeat', label: 'Repeat purchase' }, { value: 'value', label: 'Customer value' }, { value: 'geo', label: 'Country demand' }, { value: 'experiments', label: 'Experiments A–D' }]} value={task} onChange={setTask} />
      </div>
      {task === 'repeat' && (
        <>
          <div className="grid grid-2">
            <Card title={`Order within ${performance.repeatPurchase.horizonDays} days: test-period discrimination`} note={`Test snapshots: ${performance.repeatPurchase.splitSizes.test?.toLocaleString()} (positive rate ${(performance.repeatPurchase.positiveRates.test * 100).toFixed(0)}%). Best by PR-AUC: ${performance.repeatPurchase.bestModel}.`}>
              <Plot data={repeatChart} layout={{ barmode: 'group', margin: { l: 170 }, xaxis: { range: [0.5, 1] } }} height={340} />
            </Card>
            <Card title="Permutation importance (best model)" note="Drop in test PR-AUC when a feature is shuffled.">
              <Plot data={importanceChart} layout={{ margin: { l: 170 } }} height={340} />
            </Card>
          </div>
          <Card title="Full metrics" className="">
            <div className="table-scroll"><table>
              <thead><tr><th>Model</th><th className="num">ROC-AUC</th><th className="num">PR-AUC</th><th className="num">Precision</th><th className="num">Recall</th><th className="num">F1</th><th className="num">Brier</th><th className="num">P@100</th><th className="num">P@500</th><th className="num">Threshold</th><th>Hyperparameters</th></tr></thead>
              <tbody>{performance.repeatPurchase.models.map((row) => (
                <tr key={String(row.model)}><td>{row.label}</td><td className="num">{num(row.rocAuc)}</td><td className="num">{num(row.prAuc)}</td><td className="num">{num(row.precision)}</td><td className="num">{num(row.recall)}</td>
                  <td className="num">{num(row.f1)}</td><td className="num">{num(row.brier)}</td><td className="num">{num(row.precisionAt100, 2)}</td><td className="num">{num(row.precisionAt500, 2)}</td><td className="num">{num(row.threshold, 2)}</td><td className="mono">{row.params}</td></tr>
              ))}</tbody>
            </table></div>
          </Card>
          <h2 style={{ margin: '24px 0 12px' }}>Diagnostics</h2>
          <FigureGallery names={['pred_roc_pr_curves', 'pred_calibration', 'pred_confusion_matrix', 'pred_error_analysis', 'pred_feature_importance']} />
        </>
      )}
      {task === 'value' && (
        <>
          <Card title="Spend in the next 90 days: test metrics" note="Linear models use a log target with smearing back-transformation; gradient boosting uses a Poisson loss on pounds.">
            <div className="table-scroll"><table>
              <thead><tr><th>Model</th><th className="num">MAE (95% CI)</th><th className="num">RMSE</th><th className="num">Value-weighted MAE</th><th className="num">Top-10% revenue capture</th><th className="num">Total bias</th><th className="num">Spearman</th><th>Hyperparameters</th></tr></thead>
              <tbody>{performance.customerValue.models.map((row) => (
                <tr key={String(row.model)}><td>{row.label}</td><td className="num">{formatPounds(Number(row.mae))} ({formatPounds(Number(row.maeCiLow))}–{formatPounds(Number(row.maeCiHigh))})</td>
                  <td className="num">{formatPounds(Number(row.rmse))}</td><td className="num">{formatPounds(Number(row.valueWeightedMae))}</td><td className="num">{(Number(row.top10RevenueCapture) * 100).toFixed(1)}%</td>
                  <td className="num">{(Number(row.totalBias) * 100).toFixed(1)}%</td><td className="num">{num(row.spearman)}</td><td className="mono">{row.params}</td></tr>
              ))}</tbody>
            </table></div>
          </Card>
          <h2 style={{ margin: '24px 0 12px' }}>Diagnostics</h2>
          <FigureGallery names={['value_model_comparison', 'value_decile_calibration', 'value_lasso_path', 'surv_cox_hazard_ratios']} />
        </>
      )}
      {task === 'geo' && (
        <>
          <Card title="Next-quarter country demand: external-data ablation" note={`Test quarters (periods ${performance.geographic.testPeriods.join(', ')}). Dashed line: seasonal-naive baseline. Error in log revenue ≈ relative error.`}>
            <Plot data={geoChart.traces} layout={{ barmode: 'group', yaxis: { title: { text: 'Test MAE (log revenue)' } },
              shapes: geoChart.baseline ? [{ type: 'line', xref: 'paper', x0: 0, x1: 1, y0: geoChart.baseline, y1: geoChart.baseline, line: { color: MUTED, dash: 'dash', width: 1.5 } }] : [] }} height={340} />
          </Card>
          <Card title="Paired comparison against transactions-only" className="">
            <div className="table-scroll"><table>
              <thead><tr><th>Configuration</th><th className="num">MAE (log)</th><th className="num">Δ vs transactions-only (95% CI)</th><th className="num">Wilcoxon p</th><th className="num">MAE £</th></tr></thead>
              <tbody>{performance.geographic.ablation.map((row) => (
                <tr key={String(row.key)}><td>{row.label}</td><td className="num">{num(row.maeLog)}</td>
                  <td className="num">{row.diffVsTransactionOnly === null ? '—' : `${num(row.diffVsTransactionOnly)} (${num(row.diffCiLow)} to ${num(row.diffCiHigh)})`}</td>
                  <td className="num">{num(row.wilcoxonPVsTransactionOnly)}</td><td className="num">{formatPounds(Number(row.maePounds))}</td></tr>
              ))}</tbody>
            </table></div>
          </Card>
        </>
      )}
      {task === 'experiments' && (
        <>
          <Card title="Experiments A–D: nested feature sets on identical tasks" note="Δ is the change from the previous experiment (B vs A, C vs B, D vs C): PR-AUC for repeat purchase (higher is better), MAE in £ for customer value (lower is better).">
            {performance.experiments ? (
              <div className="table-scroll"><table>
                <thead><tr><th>Exp.</th><th>Task</th><th>Model</th><th className="num">Features</th><th className="num">PR-AUC</th><th className="num">MAE £</th><th className="num">Δ (95% CI)</th><th className="num">p</th></tr></thead>
                <tbody>{performance.experiments.customerAblation.map((row, index) => (
                  <tr key={index}><td>{row.experiment}</td><td>{row.task}</td><td>{row.model}</td><td className="num">{row.features}</td><td className="num">{num(row.prAuc)}</td>
                    <td className="num">{row.mae === null ? '—' : formatPounds(Number(row.mae))}</td>
                    <td className="num">{row.deltaPrimary === null ? '—' : `${num(row.deltaPrimary, 4)} (${num(row.deltaCiLow, 4)} to ${num(row.deltaCiHigh, 4)})`}</td><td className="num">{num(row.pValue)}</td></tr>
                ))}</tbody>
              </table></div>
            ) : <p className="muted">Experiments have not been run yet.</p>}
          </Card>
          <h2 style={{ margin: '24px 0 12px' }}>Figures</h2>
          <FigureGallery names={['exp_feature_ablation', 'opp_backtest_rankings', 'opp_sensitivity', 'geo_external_ablation']} />
        </>
      )}
    </>
  );
}
