import { useEffect, useState } from 'react';
import { useApi } from './components/ui';
import type { ApiMeta } from './api';
import { OverviewPage } from './pages/Overview';
import { CustomersPage } from './pages/Customers';
import { ProductsPage } from './pages/Products';
import { MarketsPage } from './pages/Markets';
import { OpportunitiesPage } from './pages/Opportunities';
import { ModelLabPage } from './pages/ModelLab';
import { ResearchPage } from './pages/Research';

const PAGES = [
  { id: 'overview', label: 'Overview', component: OverviewPage },
  { id: 'opportunities', label: 'Opportunity Explorer', component: OpportunitiesPage },
  { id: 'customers', label: 'Customer Intelligence', component: CustomersPage },
  { id: 'products', label: 'Product Intelligence', component: ProductsPage },
  { id: 'markets', label: 'Global Markets', component: MarketsPage },
  { id: 'models', label: 'Model Lab', component: ModelLabPage },
  { id: 'research', label: 'Research Findings', component: ResearchPage },
] as const;

type PageId = (typeof PAGES)[number]['id'];

function currentPage(): PageId {
  const hash = window.location.hash.replace('#/', '').split('?')[0];
  return (PAGES.find((page) => page.id === hash)?.id ?? 'overview') as PageId;
}

export function App() {
  const [page, setPage] = useState<PageId>(currentPage());
  const meta = useApi<ApiMeta>('/api/meta');
  useEffect(() => {
    const onHash = () => setPage(currentPage());
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);
  const Page = PAGES.find((entry) => entry.id === page)!.component;
  const period = meta.data?.data.analysisPeriod;
  return (
    <div className="shell">
      <nav className="sidebar" aria-label="Pages">
        <div className="brand">
          <div className="brand-mark"><span className="brand-dot" aria-hidden="true" />Terrata Business Intelligence</div>
          <div className="brand-sub">Terrata business intelligence · CSP 571 / DS 451</div>
        </div>
        {PAGES.map((entry, index) => (
          <button key={entry.id} type="button" className={`nav-item ${entry.id === page ? 'active' : ''}`} onClick={() => { window.location.hash = `#/${entry.id}`; }}>
            <span className="nav-index">{index + 1}</span>{entry.label}
          </button>
        ))}
        <div className="sidebar-foot">
          {period ? <>Data {period.dataFrom} – {period.dataTo}<br />Scored as of {period.scoredAsOf}<br />Schema v{meta.data?.data.schemaVersion}</> : 'Loading metadata…'}
        </div>
      </nav>
      <main>
        <Page />
      </main>
    </div>
  );
}
