import { useEffect, useRef } from 'react';
import maplibregl, { type ExpressionSpecification, type GeoJSONSource } from 'maplibre-gl';
import type { Market } from '../api';
import { BLUE_RAMP } from './ui';

export type MapMetric = 'revenue' | 'marketScore' | 'repeatRate' | 'forecastNextQuarter' | 'customers';

const LOG_METRICS: MapMetric[] = ['revenue', 'forecastNextQuarter', 'customers'];

// Country choropleth + label-point markers (small countries), styled after Terrata's world view.
export function MarketMap({ markets, metric, selected, onSelect }: { markets: Market[]; metric: MapMetric; selected: string | null; onSelect: (code: string) => void }) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const ready = useRef(false);

  const transform = (value: number) => (LOG_METRICS.includes(metric) ? Math.log10(Math.max(value, 1)) : value);
  // The UK is excluded from the revenue scale so export markets remain distinguishable
  const numeric = markets.filter((market) => market[metric] !== null && !(metric === 'revenue' && market.countryCode === 'GBR'))
    .map((market) => transform(market[metric] as number));
  const low = numeric.length ? Math.min(...numeric) : 0;
  const high = numeric.length ? Math.max(...numeric) : 1;

  useEffect(() => {
    if (!container.current || map.current) return;
    const instance = new maplibregl.Map({
      container: container.current,
      style: { version: 8, sources: {}, layers: [{ id: 'background', type: 'background', paint: { 'background-color': '#e9eef3' } }] },
      center: [10, 35], zoom: 1.15, attributionControl: false, dragRotate: false,
    });
    instance.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
    instance.addControl(new maplibregl.AttributionControl({ customAttribution: 'Natural Earth (public domain)' }));
    instance.on('load', async () => {
      const countries = await fetch('/countries.geojson').then((response) => response.json());
      for (const feature of countries.features) {
        const properties = feature.properties;
        properties.iso3 = properties.ISO_A3 !== '-99' ? properties.ISO_A3 : properties.ADM0_A3;
      }
      instance.addSource('countries', { type: 'geojson', data: countries, promoteId: 'iso3' });
      instance.addSource('markets', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
      instance.addLayer({ id: 'country-fill', type: 'fill', source: 'countries', paint: { 'fill-color': '#f4f2ec', 'fill-opacity': 1 } });
      instance.addLayer({ id: 'country-line', type: 'line', source: 'countries', paint: { 'line-color': '#ffffff', 'line-width': 0.6 } });
      instance.addLayer({ id: 'country-selected', type: 'line', source: 'countries', paint: { 'line-color': '#c2501c', 'line-width': 2 }, filter: ['==', ['get', 'iso3'], ''] });
      instance.addLayer({ id: 'market-points', type: 'circle', source: 'markets',
        paint: { 'circle-radius': ['interpolate', ['linear'], ['get', 'size'], 0, 3, 1, 11], 'circle-color': '#c2501c', 'circle-opacity': 0.85, 'circle-stroke-color': '#ffffff', 'circle-stroke-width': 1.5 } });
      const popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 8 });
      const describe = (code: string) => {
        const market = (instance as unknown as { markets?: Market[] }).markets?.find((entry) => entry.countryCode === code);
        if (!market) return null;
        return `<strong>${market.countryName}</strong><br/>Revenue $${Math.round(market.revenue).toLocaleString()}<br/>${market.customers} customers` +
          (market.marketScore !== null ? `<br/>Market score ${market.marketScore.toFixed(1)}` : '') +
          (market.forecastNextQuarter !== null ? `<br/>Forecast next quarter $${Math.round(market.forecastNextQuarter).toLocaleString()}` : '');
      };
      for (const layer of ['country-fill', 'market-points']) {
        instance.on('mousemove', layer, (event) => {
          const code = event.features?.[0]?.properties?.iso3 ?? event.features?.[0]?.properties?.countryCode;
          const html = code ? describe(code) : null;
          instance.getCanvas().style.cursor = html ? 'pointer' : '';
          if (html) popup.setLngLat(event.lngLat).setHTML(html).addTo(instance); else popup.remove();
        });
        instance.on('mouseleave', layer, () => { popup.remove(); instance.getCanvas().style.cursor = ''; });
        instance.on('click', layer, (event) => {
          const code = event.features?.[0]?.properties?.iso3 ?? event.features?.[0]?.properties?.countryCode;
          if (code && describe(code)) onSelectRef.current(code);
        });
      }
      ready.current = true;
      instance.fire('dataready');
    });
    map.current = instance;
    return () => { instance.remove(); map.current = null; ready.current = false; };
  }, []);

  const onSelectRef = useRef(onSelect);
  onSelectRef.current = onSelect;

  useEffect(() => {
    const instance = map.current;
    if (!instance) return;
    const apply = () => {
      (instance as unknown as { markets?: Market[] }).markets = markets;
      const stops: (string | number)[] = [];
      BLUE_RAMP.forEach((color, index) => stops.push(low + ((high - low) * index) / (BLUE_RAMP.length - 1 || 1), color));
      const match: unknown[] = ['match', ['get', 'iso3']];
      for (const market of markets) {
        const value = market[metric] as number | null;
        if (value === null || (metric === 'revenue' && market.countryCode === 'GBR')) continue;
        match.push(market.countryCode, transform(value));
      }
      match.push(-9999);
      const color = ['case', ['==', match, -9999], '#f4f2ec', ['interpolate', ['linear'], match, ...stops]] as unknown as ExpressionSpecification;
      instance.setPaintProperty('country-fill', 'fill-color', color);
      instance.setFilter('country-selected', ['==', ['get', 'iso3'], selected ?? '']);
      const sizes = markets.map((market) => Math.log10(Math.max(market.revenue, 1)));
      const minSize = Math.min(...sizes), maxSize = Math.max(...sizes);
      (instance.getSource('markets') as GeoJSONSource).setData({
        type: 'FeatureCollection',
        features: markets.filter((market) => market.geometry && ['MLT', 'SGP', 'BHR', 'HKG', 'BMU', 'CHI', 'CYP', 'LBN'].includes(market.countryCode)).map((market) => ({
          type: 'Feature', geometry: market.geometry!, properties: { countryCode: market.countryCode, size: (Math.log10(Math.max(market.revenue, 1)) - minSize) / (maxSize - minSize || 1) },
        })),
      });
    };
    if (ready.current) apply(); else instance.once('dataready', apply);
  }, [markets, metric, selected, low, high]);

  const isLog = LOG_METRICS.includes(metric);
  const label = (value: number) => (isLog ? (metric === 'customers' ? Math.round(10 ** value).toLocaleString() : `$${Math.round(10 ** value).toLocaleString()}`) :
    metric === 'repeatRate' ? `${Math.round(value * 100)}%` : value.toFixed(0));
  return (
    <div className="map-wrap">
      <div ref={container} style={{ position: 'absolute', inset: 0 }} />
      <div className="map-legend">
        <strong>{{ revenue: 'Revenue (UK excluded)', marketScore: 'Market priority score', repeatRate: 'Repeat-customer rate', forecastNextQuarter: 'Forecast next quarter', customers: 'Customers' }[metric]}</strong>
        <div className="legend-ramp" />
        <div className="legend-scale"><span>{label(low)}</span><span>{label(high)}</span></div>
        <div className="muted" style={{ marginTop: 4 }}>Gray: no data · orange dots: small markets</div>
      </div>
    </div>
  );
}

