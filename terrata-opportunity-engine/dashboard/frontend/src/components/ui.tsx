import { useEffect, useRef, useState, type ReactNode } from 'react';
import Plotly from 'plotly.js-dist-min';
import { getJson, type Envelope } from '../api';

export const SERIES = ['#2a78d6', '#eb6834', '#1baf7a', '#eda100', '#e87ba4', '#008300', '#6250d6', '#e34948'];
export const MUTED = '#898781';
export const BLUE_RAMP = ['#cde2fb', '#9ec5f4', '#6da7ec', '#3987e5', '#256abf', '#184f95', '#0d366b'];

// Fetch an API document; returns {data, error, loading}.
export function useApi<T>(path: string | null) {
  const [state, setState] = useState<{ data: Envelope<T> | null; error: string | null; loading: boolean }>({ data: null, error: null, loading: Boolean(path) });
  useEffect(() => {
    if (!path) return;
    let active = true;
    setState((previous) => ({ ...previous, loading: true, error: null }));
    getJson<T>(path)
      .then((data) => active && setState({ data, error: null, loading: false }))
      .catch((error: Error) => active && setState({ data: null, error: error.message, loading: false }));
    return () => { active = false; };
  }, [path]);
  return state;
}

export function Loading({ error }: { error?: string | null }) {
  return error ? <div className="error">Could not load data: {error}</div> : <div className="empty">Loading…</div>;
}

export function Card({ title, note, children, className = '', action }: { title?: string; note?: ReactNode; children: ReactNode; className?: string; action?: ReactNode }) {
  return (
    <section className={`card ${className}`}>
      {(title || action) && (
        <div className="card-head">
          {title && <h2>{title}</h2>}
          {action}
        </div>
      )}
      {children}
      {note && <p className="card-note">{note}</p>}
    </section>
  );
}

export function Kpi({ label, value, detail }: { label: string; value: string; detail?: string }) {
  return (
    <section className="card">
      <div className="eyebrow">{label}</div>
      <div className="kpi-value">{value}</div>
      {detail && <div className="kpi-detail">{detail}</div>}
    </section>
  );
}

const BASE_LAYOUT: Partial<Plotly.Layout> = {
  font: { family: 'system-ui, -apple-system, Segoe UI, sans-serif', size: 12, color: '#3d4557' },
  paper_bgcolor: 'rgba(0,0,0,0)',
  plot_bgcolor: 'rgba(0,0,0,0)',
  margin: { l: 56, r: 16, t: 12, b: 44 },
  xaxis: { gridcolor: '#e1e0d9', linecolor: '#c3c2b7', zeroline: false, tickfont: { color: '#52514e' } },
  yaxis: { gridcolor: '#e1e0d9', linecolor: '#c3c2b7', zeroline: false, tickfont: { color: '#52514e' } },
  legend: { orientation: 'h', y: -0.2, font: { size: 11 } },
  hoverlabel: { bgcolor: '#ffffff', bordercolor: '#cfcbc0', font: { color: '#121a2b' } },
  colorway: SERIES,
};

// Thin wrapper around Plotly.react with the dashboard theme applied.
export function Plot({ data, layout = {}, height = 300 }: { data: Plotly.Data[]; layout?: Partial<Plotly.Layout>; height?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!ref.current) return;
    const merged = {
      ...BASE_LAYOUT, ...layout, height,
      xaxis: { ...BASE_LAYOUT.xaxis, ...(layout.xaxis ?? {}) },
      yaxis: { ...BASE_LAYOUT.yaxis, ...(layout.yaxis ?? {}) },
      margin: { ...BASE_LAYOUT.margin, ...(layout.margin ?? {}) },
    };
    Plotly.react(ref.current, data, merged, { displayModeBar: false, responsive: true });
  }, [data, layout, height]);
  useEffect(() => {
    const node = ref.current;
    return () => { if (node) Plotly.purge(node); };
  }, []);
  return <div ref={ref} style={{ width: '100%', minHeight: height }} />;
}

export function Badge({ kind, children }: { kind: string; children?: ReactNode }) {
  return <span className={`badge ${kind}`}>{children ?? kind.toLowerCase()}</span>;
}

export function Segmented<T extends string>({ options, value, onChange }: { options: { value: T; label: string }[]; value: T; onChange: (value: T) => void }) {
  return (
    <div className="segmented" role="group">
      {options.map((option) => (
        <button key={option.value} type="button" className={option.value === value ? 'active' : ''} aria-pressed={option.value === value} onClick={() => onChange(option.value)}>
          {option.label}
        </button>
      ))}
    </div>
  );
}

export interface FigureEntry { group: string; title: string; interpretation: string; businessRelevance: string; png: string }

export function FigureCard({ name, figure }: { name: string; figure: FigureEntry }) {
  return (
    <figure className="card figure-card" style={{ margin: 0 }}>
      <h3 style={{ marginBottom: 8 }}>{figure.title}</h3>
      <img src={`/figures/${name}.png`} alt={figure.title} loading="lazy" />
      <figcaption>
        {figure.interpretation}
        <div className="relevance"><strong>Why it matters:</strong> {figure.businessRelevance}</div>
      </figcaption>
    </figure>
  );
}

export function FigureGallery({ names }: { names: string[] }) {
  const { data, error } = useApi<Record<string, FigureEntry>>('/api/figures');
  if (!data) return <Loading error={error} />;
  return (
    <div className="grid grid-2">
      {names.filter((name) => data.data[name]).map((name) => <FigureCard key={name} name={name} figure={data.data[name]} />)}
    </div>
  );
}
