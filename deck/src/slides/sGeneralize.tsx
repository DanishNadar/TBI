import { motion, AnimatePresence } from 'framer-motion'
import { R, fmt } from '../data'
import { HBars, Tag, SlideHead, Sources } from '../components/ui'
import type { SlideDef, SlideProps } from '../deck/types'

// Generalization beyond the one UK retailer: countries it never served, two other businesses, and another catalogue
const GEN = R.gen
type Presence = { model: string; theory: string; rocAuc: number; rocAucSd: number }
type Loco = { mae: number; naiveMae: number; diff: number; ciLow: number; ciHigh: number; beatsNaive: boolean; countries: number }
type Transfer = { business: string; variant: string; method: string; rocAuc: number; ciLow: number; ciHigh: number; baseRate: number }
type Unseen = { iso3: string; name: string; p: number; extrapolation: boolean; nearest: string }

export const OLIST = 'Olist marketplace (Brazil)'
export const CDNOW = 'CDNOW music (US)'
const PRESENCE = GEN.presence.table as Presence[]
const LOCO = GEN.loco as Record<string, Loco>
const TRANSFER = GEN.repeatTransfer as Transfer[]
const GRAVITY_AUC = PRESENCE.find((p) => p.model === 'logistic · gravity')!.rocAuc
export const transferAuc = (business: string, method: string, variant = 'raw features') => TRANSFER.find((t) => t.business === business && t.method === method && t.variant === variant)!
export const GEN_HEAD = {
  presenceAuc: GEN.presence.best.rocAuc as number,
  distanceAuc: GEN.presence.distanceOnly.rocAuc as number,
  countries: GEN.presence.best.countries as number,
  served: GEN.presence.best.positives as number,
  unseen: GEN.world.unseenCountries as number,
  exportRho: GEN.world.exportCheck.spearmanPresence as number,
  exportRhoDistance: GEN.world.exportCheck.spearmanDistanceOnly as number,
  revenueErrorCut: 1 - LOCO.logRevenue.mae / LOCO.logRevenue.naiveMae,
  cdnowZero: transferAuc(CDNOW, 'UK-trained model (zero-shot)', 'within-business percentiles').rocAuc,
  cdnowOwn: transferAuc(CDNOW, 'model trained on this business').rocAuc,
  olistOwn: transferAuc(OLIST, 'model trained on this business').rocAuc,
  olistRepeat: GEN.businessProfiles[OLIST].repeatCustomerShare as number,
  stemPrecision: GEN.semantics.auditStem.mappedPrecision as number,
  keywordCoverage: GEN.semantics.mappedRevenueShare as number,
}

const PRESENCE_LABEL: Record<string, string> = {
  distance: 'Distance only', gravity: 'Gravity (size, income, distance)', 'gravity + Linder': '+ Linder (income similarity)',
  'gravity + digital': '+ internet adoption', 'gravity + proximity': '+ EU & English', 'all theories': 'All theories',
}

export function GenCountries() {
  const rows = PRESENCE.filter((p) => p.model.startsWith('logistic')).sort((a, b) => a.rocAuc - b.rocAuc)
  const best = PRESENCE[0]
  const targets: [string, string][] = [['logRevenue', 'Revenue'], ['logCustomers', 'Customers'], ['repeatRate', 'Repeat rate'], ['logMedianOrderValue', 'Order value']]
  const unseen = (GEN.unseenTop as Unseen[]).slice(0, 7)
  const cust = GEN.customerTransfer
  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1.05fr 0.85fr 1fr', gap: 12, alignItems: 'start' }}>
      <div className="card stack" style={{ gap: 6 }}>
        <div className="row" style={{ justifyContent: 'space-between' }}><h3>Which countries become markets?</h3><Tag kind="test" label="held-out CV" /></div>
        <div className="xsmall muted">{GEN_HEAD.countries} World Bank countries · {GEN_HEAD.served} ever bought · ROC-AUC over 50 held-out folds</div>
        <HBars domain={[0.6, 1]} format={(v) => v.toFixed(2)} height={22}
          rows={rows.map((p) => ({ label: PRESENCE_LABEL[p.theory] ?? p.theory, value: p.rocAuc, tone: p === best ? 'hl' : p.theory === 'distance' ? 'base' : undefined }))} />
        <div className="xsmall">Distance alone: {GEN_HEAD.distanceAuc.toFixed(2)}. Adding market size and income (gravity): {GRAVITY_AUC.toFixed(2)}. Further theories add {fmt.signedPct(best.rocAuc - GRAVITY_AUC, 1).replace('%', ' pts')}.</div>
      </div>
      <div className="card stack" style={{ gap: 6 }}>
        <div className="row" style={{ justifyContent: 'space-between' }}><h3>Leave one country out</h3><Tag kind="test" /></div>
        <div className="xsmall muted">each served country predicted only from the others, vs their average</div>
        <table className="t"><tbody>
          {targets.map(([k, l]) => {
            const v = LOCO[k]
            return (
              <tr key={k}><td className="small">{l}</td>
                <td className="num xsmall">{Math.abs(v.mae / v.naiveMae - 1) < 0.005 ? 'no change' : `${fmt.signedPct(v.mae / v.naiveMae - 1, 0)} error`}</td>
                <td><span className={`pill ${v.beatsNaive ? 'ok' : 'no'}`}>{v.beatsNaive ? 'transfers' : 'no'}</span></td></tr>
            )
          })}
        </tbody></table>
        <div className="xsmall">Context says <b>where demand is</b>, not how buyers there behave.</div>
        <div className="xsmall muted">Customer model trained on UK buyers only, scored on {cust.exportCountries} export countries: ROC-AUC {cust.aucUkOnlyOnExports.toFixed(3)} (RFM {cust.aucRfmOnExports.toFixed(3)}).</div>
      </div>
      <div className="card stack" style={{ gap: 6 }}>
        <div className="row" style={{ justifyContent: 'space-between' }}><h3>{GEN_HEAD.unseen} countries never served</h3><Tag kind="concept" label="hypotheses" /></div>
        <div className="stack" style={{ gap: 3 }}>
          {unseen.map((u, i) => (
            <motion.div key={u.iso3} className="row" style={{ gap: 8, flexWrap: 'nowrap' }} initial={{ opacity: 0, x: 8 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.1 + i * 0.06 }}>
              <span className="xsmall" style={{ width: 118, flexShrink: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{u.name}</span>
              <span style={{ flex: 1, height: 9, borderRadius: 3, background: 'var(--night-rule)', position: 'relative' }}>
                <span style={{ position: 'absolute', inset: 0, width: `${u.p * 100}%`, borderRadius: 3, background: u.extrapolation ? '#5b6a85' : 'var(--blue-n)' }} />
              </span>
              <span className="num xsmall" style={{ width: 34, textAlign: 'right' }}>{fmt.pct(u.p, 0)}</span>
            </motion.div>
          ))}
        </div>
        <div className="xsmall">Checked against real UK gift-goods exports to those countries: Spearman <b>{GEN_HEAD.exportRho.toFixed(2)}</b> (distance alone {GEN_HEAD.exportRhoDistance.toFixed(2)}).</div>
        <div className="xsmall muted">Untestable without selling there: a high score may be an untapped market or a reason the retailer stayed away.</div>
      </div>
    </div>
  )
}

const TRANSFER_ROWS: [string, string, string][] = [
  ['UK model, applied as-is', 'UK-trained model (zero-shot)', 'raw features'],
  ['UK model, percentile features', 'UK-trained model (zero-shot)', 'within-business percentiles'],
  ['Model trained on that business', 'model trained on this business', 'raw features'],
  ['RFM rule', 'RFM rank rule', 'raw features'],
]
export function GenBusinesses() {
  const bg = GEN.brazilGravity
  const sem = GEN.semantics
  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1.15fr 0.9fr 0.95fr', gap: 12, alignItems: 'start' }}>
      <div className="card stack" style={{ gap: 6 }}>
        <div className="row" style={{ justifyContent: 'space-between' }}><h3>Same customer model, other businesses</h3><Tag kind="test" /></div>
        <div className="xsmall muted">order within 60 days · 8 portable features · time-split test</div>
        {[CDNOW, OLIST].map((b) => (
          <div key={b} className="stack" style={{ gap: 2 }}>
            <div className="small" style={{ fontWeight: 650 }}>{b} <span className="xsmall muted">· {fmt.pct(GEN.businessProfiles[b].repeatCustomerShare, 0)} of customers ever repeat</span></div>
            <HBars domain={[0.5, 0.9]} format={(v) => v.toFixed(3)} tickFormat={(v) => v.toFixed(1)} height={20}
              rows={TRANSFER_ROWS.map(([l, m, v]) => { const t = transferAuc(b, m, v); return { label: l, value: t.rocAuc, lo: t.ciLow, hi: t.ciHigh, tone: m.startsWith('UK') ? 'hl' : m.startsWith('RFM') ? 'base' : undefined } })} />
          </div>
        ))}
      </div>
      <div className="card stack" style={{ gap: 6 }}>
        <div className="row" style={{ justifyContent: 'space-between' }}><h3>Gravity inside Brazil</h3><Tag kind="test" label="leave-one-state-out" /></div>
        <div className="xsmall muted">Olist revenue by {bg.states} states · IBGE population and GDP · distance from {bg.hubState}</div>
        <div className="row" style={{ gap: 18 }}>
          <div><div className="bignum" style={{ fontSize: 30, color: 'var(--orange)' }}>{bg.rSquared.toFixed(2)}</div><div className="xsmall muted">R²</div></div>
          <div><div className="bignum" style={{ fontSize: 30 }}>{bg.loso['OLS gravity'].mae.toFixed(2)}</div><div className="xsmall muted">held-out error · mean {bg.loso['naive mean'].mae.toFixed(2)}</div></div>
        </div>
        <div className="xsmall">The <b>theory</b> transfers: distance decays demand in both. The UK's fitted elasticities rank Brazilian states at ρ {bg.ukElasticitiesSpearman.toFixed(2)}, but population alone gets {bg.populationOnlySpearman.toFixed(2)}.</div>
      </div>
      <div className="card stack" style={{ gap: 6 }}>
        <div className="row" style={{ justifyContent: 'space-between' }}><h3>Product semantics</h3><span className="pill no">failed</span></div>
        <div className="xsmall muted">UK product vocabulary applied to Olist’s {sem.olistCategories} categories</div>
        <table className="t"><thead><tr><th>Method</th><th>Revenue covered</th><th>Correct</th></tr></thead><tbody>
          <tr><td className="xsmall">Keyword rules</td><td className="num xsmall">{fmt.pct(sem.mappedRevenueShare, 0)}</td><td className="num xsmall">{fmt.pct(sem.auditKeyword.mappedPrecision, 0)}</td></tr>
          <tr><td className="xsmall">Description stems</td><td className="num xsmall">{fmt.pct(sem.fuzzyMappedRevenueShare, 0)}</td><td className="num xsmall">{fmt.pct(sem.auditStem.mappedPrecision, 0)}</td></tr>
        </tbody></table>
        <div className="xsmall">Preferences do not carry over (ρ {sem.preferenceSpearman.toFixed(2)}), and only {fmt.pct(sem.olistMultiCategoryOrderShare, 1)} of Olist orders mix categories, so UK co-purchase rules have nothing to act on.</div>
        <div className="xsmall muted">Next: a shared product ontology and multilingual text embeddings.</div>
      </div>
    </div>
  )
}

// Ambition, what was achieved, and what Terrata does next: the closing table
export const AMBITIONS: { aim: string; got: string; status: 'ok' | 'mid' | 'no'; next: string }[] = [
  { aim: 'Predict what each customer does next', got: `repeat ROC-AUC ${R.repeat.models.find((m: { model: string }) => m.model === 'gradientBoosting').rocAuc.toFixed(3)} vs RFM ${R.repeat.models.find((m: { model: string }) => m.model === 'rfmRule').rocAuc.toFixed(3)}`, status: 'ok', next: 'retrain per business' },
  { aim: 'Use global context to sharpen forecasts', got: 'annual ✕ · daily holidays + weather ✓', status: 'mid', next: 'live local APIs: weather, events, news' },
  { aim: 'Score countries never served', got: `presence AUC ${GEN_HEAD.presenceAuc.toFixed(2)} · size ✓ · behaviour ✕`, status: 'mid', next: 'validate with real market entry' },
  { aim: 'Work for any business', got: `CDNOW ${GEN_HEAD.cdnowZero.toFixed(2)} zero-shot · Olist ${GEN_HEAD.olistOwn.toFixed(2)}`, status: 'mid', next: 'more businesses’ sales via APIs' },
  { aim: 'Shared product semantics', got: `stem matches ${fmt.pct(GEN_HEAD.stemPrecision, 0)} correct`, status: 'no', next: 'scraped catalogues, ontology, embeddings' },
]
export const LESSONS = ['RFM is a strong, portable baseline: beat it or explain why not', 'Split by time; hold out the exact unit you claim to generalize to', 'Context helps only at the resolution of the decision', 'Theories travel further than fitted coefficients']

function SGeneralize({ step, n }: SlideProps) {
  return (
    <>
      <SlideHead n={n} section="Beyond the dataset · generalization" title="How far does it reach? Unseen countries and other businesses"
        lede="Every test holds out what it generalizes to: a country, a Brazilian state, or a whole business is scored only by a model that never saw it." />
      <div className="row" style={{ gap: 6, marginBottom: 10 }}>
        {['1 · Countries the retailer never served', '2 · Other businesses and catalogues'].map((s, i) => <span key={s} className={`chip ${step === i ? 'on' : ''}`}>{s}</span>)}
      </div>
      <AnimatePresence mode="wait">
        <motion.div key={step} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>{step === 0 ? <GenCountries /> : <GenBusinesses />}</motion.div>
      </AnimatePresence>
      <Sources files={['reports/15_generalization.md', 'outputs/metrics/generalization.json', 'r_analysis/10_generalization.md', 'src/opportunityEngine/generalization/']} tags={['test']} />
    </>
  )
}

export const generalizeSlide: SlideDef = {
  id: 'generalize', title: 'Generalization: unseen countries and other businesses', section: 'Generalization', theme: 'dark', steps: 2, Component: SGeneralize,
  notes: [
    `Say: The ambition was intelligence for any business, anywhere, so I tested it. World Bank data for ${GEN_HEAD.countries} countries predicts which ever bought from the retailer at ROC-AUC ${GEN_HEAD.presenceAuc.toFixed(2)}; leaving one country out, market size transfers but buyer behaviour does not.`,
    `Say: (Advance) The UK customer model works on CDNOW without retraining (${GEN_HEAD.cdnowZero.toFixed(2)} vs ${GEN_HEAD.cdnowOwn.toFixed(2)}), fails on Olist where only ${fmt.pct(GEN_HEAD.olistRepeat, 0)} of customers return, gravity holds across Brazilian states, and product semantics did not transfer.`,
  ],
  sources: ['reports/15_generalization.md'],
}

// What one term produced, counted from the outputs
export const TALLY: [string, string][] = [
  [fmt.int(R.kpis.rawRows), 'raw lines cleaned'],
  ['12', 'external sources joined'],
  [String(GEN_HEAD.countries), 'countries scored'],
  ['3', 'businesses tested'],
  [String(Object.values(R.engine.opportunityCounts as Record<string, number>).reduce((a, b) => a + b, 0)), 'ranked opportunities'],
  ['10', 'R Markdown reports'],
]
