// Typed client for the Terrata Business Intelligence Engine REST API. Responses use the {data, meta} envelope.

export interface ApiMeta {
  schemaVersion: string;
  engineVersion: string;
  generatedAt: string;
  analysisPeriod: { dataFrom: string; dataTo: string; scoredAsOf: string };
  [key: string]: unknown;
}

export interface Envelope<T> {
  data: T;
  meta: ApiMeta;
  pagination?: { total: number; offset: number; limit: number; hasMore: boolean };
}

export interface ScoreComponent { name: string; value: number; weight: number; contribution: number; rawValue: number | null; rawUnit: string | null }
export interface EvidenceItem { evidenceType: 'observed' | 'model' | 'association' | 'context'; label: string; value: number | string | null; unit: string | null; source: string }
export type ConfidenceLabel = 'HIGH' | 'MEDIUM' | 'LOW' | 'EMERGING';

export interface Opportunity {
  id: string;
  type: string;
  category: 'customer' | 'product' | 'market';
  title: string;
  rank: number;
  target: {
    kind: string; customerRef: string | null; productId: string | null; productDescription: string | null;
    relatedProductDescription: string | null; segment: string | null; category: string | null;
    countryCode: string | null; countryName: string | null;
  };
  score: { value: number; scale: string; definition: string; components: ScoreComponent[] };
  predictedOutcome: { metric: string; value: number; unit: string; horizonDays: number | null; intervalLow: number | null; intervalHigh: number | null; intervalLevel: number | null } | null;
  evidence: EvidenceItem[];
  explanation: string;
  confidence: { label: ConfidenceLabel; score: number; factors: { name: string; value: number; weight: number; contribution: number }[] };
  uncertainty: string;
  limitations: string[];
  suggestedAction: string;
  estimatedValue: { value: number; unit: string; description: string; assumptions: string[] } | null;
  evidenceType: 'demonstrated' | 'predicted' | 'speculative';
  modelVersion: string;
  models: string[];
  analysisPeriod: { dataFrom: string; dataTo: string; scoredAsOf: string };
}

export interface Market {
  countryCode: string; countryCodeAlpha2: string | null; countryName: string; region: string;
  geometry: { type: 'Point'; coordinates: [number, number] } | null;
  revenue: number; revenueShare: number; customers: number; orders: number;
  avgOrderValue: number | null; repeatRate: number | null; repeatRateInterval: [number | null, number | null];
  forecastNextQuarter: number | null; forecastInterval: [number, number] | null; marketScore: number | null; marketCluster: string | null;
  context: Record<string, number | null>; topCategories: { category: string; revenue: number }[]; opportunityIds: string[]; dataQuality: string;
}

export interface MarketDetail extends Market {
  monthlyRevenue: { month: string; revenue: number }[];
  categoryPreferenceIndex: Record<string, number>;
}

const cache = new Map<string, Promise<unknown>>();

export async function getJson<T>(path: string): Promise<Envelope<T>> {
  if (!cache.has(path)) {
    cache.set(path, fetch(path).then(async (response) => {
      const body = await response.json();
      if (!response.ok) throw new Error(body?.error?.message ?? `Request failed (${response.status})`);
      return body;
    }).catch((error) => {
      cache.delete(path);
      throw error;
    }));
  }
  return cache.get(path) as Promise<Envelope<T>>;
}

export const formatUsd = (value: number | null | undefined, digits = 0): string => {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  const absolute = Math.abs(value);
  if (absolute >= 1e6) return `$${(value / 1e6).toFixed(2)}M`;
  if (absolute >= 1e4) return `$${(value / 1e3).toFixed(1)}k`;
  return `$${value.toLocaleString('en-US', { maximumFractionDigits: digits })}`;
};

export const formatPercent = (value: number | null | undefined, digits = 0): string =>
  value === null || value === undefined || Number.isNaN(value) ? '—' : `${(value * 100).toFixed(digits)}%`;

export const humanize = (text: string): string => text.replace(/_/g, ' ').replace(/([a-z])([A-Z])/g, '$1 $2').toLowerCase();
