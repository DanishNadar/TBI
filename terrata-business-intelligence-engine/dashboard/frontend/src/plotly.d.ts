// Minimal typings for the prebuilt Plotly bundle (the full @types/plotly.js is not needed).
declare namespace Plotly {
  type Data = Record<string, unknown>;
  type Layout = Record<string, any>;
}

declare module 'plotly.js-dist-min' {
  const Plotly: {
    react: (root: HTMLElement, data: Plotly.Data[], layout?: Partial<Plotly.Layout>, config?: Record<string, unknown>) => Promise<unknown>;
    purge: (root: HTMLElement) => void;
  };
  export default Plotly;
}
